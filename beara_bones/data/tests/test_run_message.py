"""The message about a refused download: what was refused, which night it is and when it is over (ADR-0033)."""

import itertools
import re
import uuid
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase

from data.models import League, PipelineRun, Season
from data.pipeline_runner import alert_text
from data.refusals import nights_refused, not_put_back, reason
from data.run_message import GUIDE, Refused, is_over, over_message, refused_message
from football import comparison
from football.gates import GateFailure
from football.object_store import DAMAGED, LOG_SAYS_WHY, NO_ANSWER
from football.stages import GatesFailed, Source, StageResult

from .helpers import _published

G = "https://github.com/itsbillw/beara_bones/blob/main/docs/pipeline.md#when-a-download-is-refused"
MADRID = ZoneInfo("Europe/Madrid")

# What the comparison and the stage say (football.comparison, football.stages).
FEWER = "The new download has 12 games, and ours has 380. 158 games with a result are missing."
EMPTY = "The new download is empty, and ours has 380 games."
BROKEN = f"Our copy couldn't be read ({DAMAGED}). The new download has 12 games, 12 of them with a result."
BROKEN_EMPTY = f"The new download is empty, and our copy couldn't be read ({DAMAGED})."
UNDER = "The new download has 12 games, and you accepted no fewer than 171."
SHOWS = "The site still shows ours."
UNCHANGED = "Nothing on the site has changed."
NO_SEASON = (
    "Nothing was accepted. We have no copy of this season, so it needs no ACCEPT_ words. "
    "Check the league's number and the year, then type the line again without them."
)
NO_COPY = (
    "The Pi's football data file has no copy of this league, and none could be loaded into it. "
    "This league may be missing from the site, now or after the next update."
)
NO_COPIES = (
    "The Pi's football data file has no copy of these leagues, and none could be loaded into it. "
    "They may be missing from the site, now or after the next update."
)
FIRST = (
    "Nothing to do tonight: it tries again tomorrow. "
    f"If a club has really left the league, or this goes on for three nights: {G}"
)
FIRST_EMPTY = (
    "Nothing to do tonight: it tries again tomorrow. An empty answer can't be accepted. After three nights, ask Claude."
)
REBUILD = "When you can, type this on the Pi: make rebuild-football. It loads our stored copies again, and may bring"
LATER = "If not, a good download on a later night will."
STEPS = f"The steps, and what to do if a club has really left or this goes on for three nights: {G}"
MEANS = f"What each case means, and what to do if a club has really left a league: {G}"


def _leagues() -> None:
    League.objects.all().delete()
    Season.objects.all().delete()
    for order, (number, name) in enumerate(
        [(39, "Premier League"), (40, "Championship"), (61, "Ligue 1"), (78, "Bundesliga"), (135, "Serie A")]
    ):
        League.objects.create(id=number, name=name, order=order)
    League.objects.create(id=140, name="La Liga", order=5)
    League.objects.create(id=357, name="League of Ireland", order=6, calendar=League.Calendar.CALENDAR)
    Season.objects.create(api_year=2026, display="2026/27", is_current=True, is_current_calendar=True)
    Season.objects.create(api_year=2019, display="2019/20")
    Season.objects.create(api_year=2010, display="2010/11")


def _refused(
    league: int = 39,
    season: int = 2026,
    *,
    check: str = comparison.FEWER_GAMES,
    sentences: str = FEWER,
    night: int = 1,
    no_copy: bool = False,
    have_copy: bool = True,
) -> Refused:
    return Refused(league, season, check, sentences, night, no_copy, have_copy)


def _empty(**kwargs: Any) -> Refused:
    return _refused(check=comparison.EMPTY, sentences=EMPTY, **kwargs)


def _message(*refused: Refused, others: int = 0, fine: bool = True, nightly: bool = True, **kwargs: Any) -> str:
    return refused_message(list(refused), others=others, fine=fine, nightly=nightly, **kwargs)


def _one(sentences: str, ending: str, *, name: str = "Premier League 2026/27", middle: str = SHOWS) -> str:
    return f"{name} wasn't updated.\n\n{sentences} {middle}\n\n{ending}"


class OneLeagueTests(TestCase):
    def setUp(self) -> None:
        _leagues()

    def test_the_address(self) -> None:
        self.assertEqual(GUIDE, G)

    def test_the_first_night_is_the_designs_text(self) -> None:
        self.assertEqual(
            _message(_refused(), others=6),
            "Premier League 2026/27 wasn't updated. The other 6 leagues are fine.\n\n"
            "The new download has 12 games, and ours has 380. 158 games with a result are missing. "
            "The site still shows ours.\n\n"
            "Nothing to do tonight: it tries again tomorrow. "
            f"If a club has really left the league, or this goes on for three nights: {G}",
        )

    def test_the_last_paragraph_for_each_row_and_column(self) -> None:
        past = {"season": 2019}
        rows: list[tuple[str, dict[str, Any], bool, str, str]] = [
            (
                "past",
                past,
                True,
                f"It isn't tried again by itself. What to do: {G}",
                "It isn't tried again by itself, and an empty answer can't be accepted. Please ask Claude.",
            ),
            (
                "third night",
                {"night": 3},
                True,
                f"This is night 3. Please look at what is missing: {G}",
                "This is night 3. An empty answer can't be accepted. Please ask Claude.",
            ),
            (
                "fifth night",
                {"night": 5},
                True,
                f"This is night 5. Please look at what is missing: {G}",
                "This is night 5. An empty answer can't be accepted. Please ask Claude.",
            ),
            (
                "by hand",
                {},
                False,
                f"Nothing to do: tonight's update tries again. If a club has really left the league: {G}",
                "Nothing to do: tonight's update tries again. An empty answer can't be accepted. "
                "After three nights, ask Claude.",
            ),
            (
                "second night",
                {"night": 2},
                True,
                "This is the second night. It tries again tomorrow. "
                f"If a club has really left the league, or it goes on tomorrow: {G}",
                "This is the second night. It tries again tomorrow. An empty answer can't be accepted. "
                "If it goes on tomorrow, ask Claude.",
            ),
            ("first night", {}, True, FIRST, FIRST_EMPTY),
            # Two rows fit: the first one wins.
            (
                "past, third night, by hand",
                {"season": 2019, "night": 3},
                False,
                f"It isn't tried again by itself. What to do: {G}",
                "It isn't tried again by itself, and an empty answer can't be accepted. Please ask Claude.",
            ),
            (
                "third night, by hand",
                {"night": 3},
                False,
                f"This is night 3. Please look at what is missing: {G}",
                "This is night 3. An empty answer can't be accepted. Please ask Claude.",
            ),
            (
                "second night, by hand",
                {"night": 2},
                False,
                f"Nothing to do: tonight's update tries again. If a club has really left the league: {G}",
                "Nothing to do: tonight's update tries again. An empty answer can't be accepted. "
                "After three nights, ask Claude.",
            ),
        ]
        for case, facts, nightly, full, empty in rows:
            name = f"Premier League {'2019/20' if facts.get('season') == 2019 else '2026/27'}"
            with self.subTest(case):
                self.assertEqual(_message(_refused(**facts), nightly=nightly), _one(FEWER, full, name=name))
            with self.subTest(case, answer="empty"):
                self.assertEqual(_message(_empty(**facts), nightly=nightly), _one(EMPTY, empty, name=name))

    def test_a_damaged_copy_comes_before_every_row(self) -> None:
        waiting = "Waiting won't mend this. Please ask Claude."
        cases: list[tuple[str, dict[str, Any], bool, str]] = [
            ("first night", {}, True, waiting),
            ("by hand", {}, False, waiting),
            ("second night", {"night": 2}, True, f"This is the second night. {waiting}"),
            ("third night", {"night": 3}, True, f"This is night 3. {waiting}"),
            ("third night by hand", {"night": 3}, False, f"This is night 3. {waiting}"),
            ("past", {"season": 2019, "night": 2}, True, waiting),
        ]
        for case, facts, nightly, ending in cases:
            name = f"Premier League {'2019/20' if facts.get('season') == 2019 else '2026/27'}"
            for check, sentences in ((comparison.UNREADABLE, BROKEN), (comparison.EMPTY, BROKEN_EMPTY)):
                with self.subTest(case, check=check):
                    refused = _refused(check=check, sentences=sentences, **facts)
                    self.assertEqual(_message(refused, nightly=nightly), _one(sentences, ending, name=name))

    def test_the_other_reasons_for_an_unreadable_copy_keep_the_tables_rows(self) -> None:
        for why in (NO_ANSWER, LOG_SAYS_WHY):
            sentences = f"Our copy couldn't be read ({why}). The new download has 12 games, 12 of them with a result."
            with self.subTest(why):
                refused = _refused(check=comparison.UNREADABLE, sentences=sentences)
                self.assertEqual(_message(refused), _one(sentences, FIRST))

    def test_numbers_that_the_owner_typed(self) -> None:
        ending = f"Nothing was accepted. Before you try again, please look at what is missing: {G}"
        cases: list[tuple[str, dict[str, Any], bool]] = [
            ("by hand", {}, False),
            ("third night", {"night": 3}, False),
            ("past", {"season": 2019}, False),
        ]
        for case, facts, nightly in cases:
            name = f"Premier League {'2019/20' if facts.get('season') == 2019 else '2026/27'}"
            refused = _refused(check=comparison.UNDER_ACCEPTED, sentences=UNDER, **facts)
            with self.subTest(case):
                self.assertEqual(_message(refused, nightly=nightly), _one(UNDER, ending, name=name))

    def test_a_damaged_copy_comes_before_the_typed_numbers(self) -> None:
        sentences = (
            f"The new download has 12 games with a result, and our copy couldn't be read ({DAMAGED}). "
            "To accept that, add ACCEPT_RESULTS=12."
        )
        refused = _refused(check=comparison.UNDER_ACCEPTED, sentences=sentences)
        self.assertEqual(
            _message(refused, nightly=False), _one(sentences, "Waiting won't mend this. Please ask Claude.")
        )

    def test_an_accept_run_for_a_season_without_a_copy(self) -> None:
        for check, sentences in (
            (comparison.UNDER_ACCEPTED, UNDER),
            (comparison.EMPTY, "The new download is empty."),
        ):
            with self.subTest(check):
                refused = _refused(check=check, sentences=sentences, have_copy=False)
                self.assertEqual(_message(refused, nightly=False), _one(sentences, NO_SEASON, middle=UNCHANGED))

    def test_the_league_of_ireland_has_a_season_of_one_year(self) -> None:
        self.assertEqual(_message(_refused(357)), _one(FEWER, FIRST, name="League of Ireland 2026"))

    def test_a_league_that_is_not_in_admin(self) -> None:
        self.assertTrue(_message(_refused(999)).startswith("League 999 2026/27 wasn't updated."))

    def test_the_other_leagues(self) -> None:
        head = "Premier League 2026/27 wasn't updated."
        cases: list[tuple[str, dict[str, Any], str]] = [
            ("one", {"others": 1}, f"{head} The other league is fine."),
            ("none", {"others": 0}, head),
            ("seasons", {"others": 101, "several_seasons": True}, f"{head} The other 101 seasons are fine."),
            ("one season", {"others": 1, "several_seasons": True}, f"{head} The other season is fine."),
            ("something else failed", {"others": 6, "fine": False}, head),
        ]
        for case, kwargs, expected in cases:
            with self.subTest(case):
                self.assertEqual(_message(_refused(), **kwargs).split("\n\n")[0], expected)


class NoCopyTests(TestCase):
    """The data file has no copy of the league: a second failure says so."""

    def setUp(self) -> None:
        _leagues()

    def test_the_first_night(self) -> None:
        self.assertEqual(
            _message(_refused(no_copy=True), others=6),
            "Premier League 2026/27 wasn't updated. The other 6 leagues were updated.\n\n"
            f"{FEWER} {NO_COPY}\n\n"
            f"{REBUILD} the league back. {LATER} {STEPS}",
        )

    def test_the_night_stands_before_the_command_from_the_second(self) -> None:
        for night, words in ((2, "This is the second night. "), (3, "This is night 3. ")):
            for nightly in (True, False):
                with self.subTest(night=night, nightly=nightly):
                    self.assertEqual(
                        _message(_refused(night=night, no_copy=True), nightly=nightly),
                        _one(FEWER, f"{words}{REBUILD} the league back. {LATER} {STEPS}", middle=NO_COPY),
                    )

    def test_an_empty_answer_gets_the_command_too(self) -> None:
        self.assertEqual(
            _message(_empty(no_copy=True)), _one(EMPTY, f"{REBUILD} the league back. {LATER} {STEPS}", middle=NO_COPY)
        )

    def test_a_past_season(self) -> None:
        self.assertEqual(
            _message(_refused(season=2019, night=2, no_copy=True), nightly=False),
            _one(
                FEWER,
                f"{REBUILD} the league back. If not, please ask Claude: a past season isn't tried again by itself. "
                f"The steps, and what to do if a club has really left: {G}",
                name="Premier League 2019/20",
                middle=NO_COPY,
            ),
        )

    def test_a_damaged_copy_comes_before_the_command(self) -> None:
        refused = _refused(check=comparison.UNREADABLE, sentences=BROKEN, night=2, no_copy=True)
        self.assertEqual(
            _message(refused),
            _one(BROKEN, "This is the second night. Waiting won't mend this. Please ask Claude.", middle=NO_COPY),
        )

    def test_the_guide_quotes_the_message(self) -> None:
        guide = (Path(__file__).parents[3] / "docs" / "pipeline.md").read_text()
        part = guide.split("### If the message says the data file has no copy")[1].split("\n###")[0]
        quote = " ".join(line.lstrip("> ") for line in part.splitlines() if line.startswith(">"))
        self.assertTrue(quote)
        self.assertIn(quote, _message(_refused(no_copy=True)).replace("\n\n", " "))


def _after_name(sentence: str) -> str:
    """The sentence as it reads after "For <league>: "."""
    return sentence[0].lower() + sentence[1:]


class SeveralTests(TestCase):
    def setUp(self) -> None:
        _leagues()

    def test_seven_on_the_first_night(self) -> None:
        def fewer(missing: int, ours: int) -> str:
            return f"The new download has 12 games, and ours has {ours}. {missing} games with a result are missing."

        found = [
            (39, 158, 380),
            (40, 240, 552),
            (61, 130, 306),
            (78, 125, 306),
            (135, 150, 380),
            (140, 140, 380),
            (357, 90, 180),
        ]
        refused = [_refused(league, sentences=fewer(missing, ours)) for league, missing, ours in found]
        self.assertEqual(
            _message(*refused),
            "7 leagues weren't updated. The site still shows our copies.\n\n"
            f"Premier League 2026/27: {fewer(158, 380)}\n\n"
            f"Championship 2026/27: {fewer(240, 552)}\n\n"
            f"Ligue 1 2026/27: {fewer(130, 306)}\n\n"
            f"Bundesliga 2026/27: {fewer(125, 306)}\n\n"
            f"Serie A 2026/27: {fewer(150, 380)}\n\n"
            "And 2 more.\n\n"
            "Nothing to do tonight: it tries again tomorrow. "
            f"If a club has really left a league, or this goes on for three nights: {G}",
        )

    def test_two_of_seven_that_differ(self) -> None:
        ireland = "The new download is empty, and ours has 180 games."
        # The higher row comes first, whatever order the run had.
        refused = [
            _refused(357, check=comparison.EMPTY, sentences=ireland),
            _refused(39, night=2),
        ]
        self.assertEqual(
            _message(*refused, others=5),
            "2 leagues weren't updated. The site still shows our copies. The other 5 leagues are fine.\n\n"
            f"Premier League 2026/27: {FEWER} This is the second night. It tries again tomorrow.\n\n"
            f"League of Ireland 2026: {ireland} Nothing to do tonight: it tries again tomorrow. "
            "An empty answer can't be accepted. After three nights, ask Claude.\n\n"
            f"{MEANS}",
        )

    def test_by_hand(self) -> None:
        past = "The new download has 12 games, and ours has 380. 368 games with a result are missing."
        refused = [
            _refused(39, 2019, sentences=past),
            _refused(140, check=comparison.UNREADABLE, sentences=BROKEN),
        ]
        self.assertEqual(
            _message(*refused, nightly=False),
            "2 leagues weren't updated. The site still shows our copies.\n\n"
            f"La Liga 2026/27: {BROKEN} Waiting won't mend this. Please ask Claude.\n\n"
            f"Premier League 2019/20: {past} It isn't tried again by itself.\n\n"
            f"{MEANS}",
        )

    def test_the_short_endings(self) -> None:
        refused = [_refused(39, night=3), _refused(40), _empty(league=61, season=2019)]
        self.assertEqual(
            _message(*refused, nightly=False).split("\n\n")[1:-1],
            [
                f"Ligue 1 2019/20: {EMPTY} It isn't tried again by itself, and an empty answer can't be accepted. "
                "Please ask Claude.",
                f"Premier League 2026/27: {FEWER} This is night 3. Please look at what is missing.",
                f"Championship 2026/27: {FEWER} Nothing to do: tonight's update tries again.",
            ],
        )

    def test_past_seasons_of_one_league_that_end_alike(self) -> None:
        refused = [_refused(39, 2019), _refused(39, 2010)]
        self.assertEqual(
            _message(*refused, others=1, several_seasons=True, nightly=False),
            "2 seasons weren't updated. The site still shows our copies. The other season is fine.\n\n"
            f"Premier League 2019/20: {FEWER}\n\n"
            f"Premier League 2010/11: {FEWER}\n\n"
            f"They aren't tried again by themselves. What to do: {G}",
        )

    def test_hidden_leagues_count_for_a_shared_ending(self) -> None:
        refused = [_refused(league) for league in (39, 40, 61, 78, 135)] + [_refused(140, night=2)]
        message = _message(*refused)
        self.assertIn("And 1 more.", message)
        self.assertTrue(message.endswith(MEANS))

    def test_the_web_address_is_there_once(self) -> None:
        for refused in (
            [_refused(39), _refused(40, night=3)],
            [_refused(39, no_copy=True), _refused(40, night=3)],
            [_refused(39), _refused(40)],
        ):
            with self.subTest(refused=refused):
                self.assertEqual(_message(*refused).count("https://"), 1)

    def test_every_league_without_a_copy(self) -> None:
        refused = [_refused(39, night=2, no_copy=True), _refused(40, night=2, no_copy=True)]
        self.assertEqual(
            _message(*refused, others=5),
            f"2 leagues weren't updated. {NO_COPIES} The other 5 leagues were updated.\n\n"
            f"Premier League 2026/27: {FEWER} This is the second night.\n\n"
            f"Championship 2026/27: {FEWER} This is the second night.\n\n"
            f"{REBUILD} the leagues back. {LATER} {STEPS}",
        )

    def test_only_some_without_a_copy(self) -> None:
        refused = [_refused(39), _refused(40, night=3, no_copy=True)]
        self.assertEqual(
            _message(*refused, others=1),
            "2 leagues weren't updated. The other league was updated.\n\n"
            f"Championship 2026/27: {FEWER} {NO_COPY} This is night 3.\n\n"
            f"Premier League 2026/27: {FEWER} {SHOWS} It tries again tomorrow.\n\n"
            f"For Championship 2026/27: {_after_name(REBUILD)} the league back. {LATER} {STEPS}",
        )

    def test_by_hand_the_others_wait_for_tonight(self) -> None:
        self.assertEqual(
            _message(_refused(39), _refused(40, no_copy=True), nightly=False),
            "2 leagues weren't updated.\n\n"
            f"Championship 2026/27: {FEWER} {NO_COPY}\n\n"
            f"Premier League 2026/27: {FEWER} {SHOWS} Tonight's update tries again.\n\n"
            f"For Championship 2026/27: {_after_name(REBUILD)} the league back. {LATER} {STEPS}",
        )

    def test_an_empty_answer_among_others_without_a_copy(self) -> None:
        self.assertEqual(
            _message(_empty(league=39), _refused(40, no_copy=True)),
            "2 leagues weren't updated.\n\n"
            f"Championship 2026/27: {FEWER} {NO_COPY}\n\n"
            f"Premier League 2026/27: {EMPTY} {SHOWS} It tries again tomorrow.\n\n"
            f"For Championship 2026/27: {_after_name(REBUILD)} the league back. {LATER} {STEPS}",
        )

    def test_the_night_stays_with_the_others(self) -> None:
        message = _message(_refused(39, night=2), _refused(40, no_copy=True)).split("\n\n")
        self.assertEqual(
            message[2], f"Premier League 2026/27: {FEWER} {SHOWS} This is the second night. It tries again tomorrow."
        )

    def test_two_to_four_without_a_copy_are_named(self) -> None:
        for leagues, names in (
            ((40, 61), "Championship 2026/27 and Ligue 1 2026/27"),
            ((40, 61, 135), "Championship 2026/27, Ligue 1 2026/27 and Serie A 2026/27"),
            ((40, 61, 78, 135), "Championship 2026/27, Ligue 1 2026/27, Bundesliga 2026/27 and Serie A 2026/27"),
        ):
            with self.subTest(leagues):
                refused = [_refused(39)] + [_refused(league, no_copy=True) for league in leagues]
                self.assertEqual(
                    _message(*refused).split("\n\n")[-1],
                    f"For {names}: {_after_name(REBUILD)} them back. {LATER} {STEPS}",
                )

    def test_five_or_more_without_a_copy_are_counted(self) -> None:
        refused = [_refused(39)] + [_refused(league, no_copy=True) for league in (40, 61, 78, 135, 140, 357)]
        message = _message(*refused).split("\n\n")
        self.assertIn("And 2 more.", message)
        self.assertEqual(
            message[-1],
            f"For the 6 leagues with no copy in the data file: {_after_name(REBUILD)} them back. {LATER} {STEPS}",
        )

    def test_seasons_of_one_league_without_a_copy(self) -> None:
        years = (2010, 2011, 2012, 2013, 2014)
        refused = [_refused(39)] + [_refused(39, year, no_copy=True) for year in years]
        self.assertEqual(
            _message(*refused).split("\n\n")[-1],
            f"For the 5 seasons with no copy in the data file: {_after_name(REBUILD)} them back. "
            "If not, please ask Claude: a past season isn't tried again by itself. "
            f"The steps, and what to do if a club has really left: {G}",
        )

    def test_current_and_past_without_a_copy(self) -> None:
        refused = [_refused(39, 2019, no_copy=True), _refused(40, no_copy=True)]
        self.assertEqual(
            _message(*refused).split("\n\n")[-1],
            f"{REBUILD} the leagues back. {LATER} A past season isn't tried again by itself: "
            f"if it is still missing, please ask Claude. {STEPS}",
        )

    def test_past_seasons_without_a_copy(self) -> None:
        refused = [_refused(39, 2019, no_copy=True), _refused(39, 2010, no_copy=True)]
        message = _message(*refused, nightly=False).split("\n\n")
        self.assertEqual(
            message[0],
            "2 seasons weren't updated. The Pi's football data file has no copy of these seasons, and none could be "
            "loaded into it. They may be missing from the site, now or after the next update.",
        )
        self.assertEqual(
            message[-1],
            f"{REBUILD} the seasons back. If not, please ask Claude: a past season isn't tried again by itself. "
            f"The steps, and what to do if a club has really left: {G}",
        )

    def test_a_damaged_copy_among_those_without_one(self) -> None:
        refused = [
            _refused(39, check=comparison.UNREADABLE, sentences=BROKEN, no_copy=True),
            _refused(40, no_copy=True),
        ]
        paragraphs = _message(*refused).split("\n\n")
        self.assertEqual(paragraphs[1], f"Premier League 2026/27: {BROKEN} Waiting won't mend this. Please ask Claude.")
        self.assertEqual(paragraphs[2], f"Championship 2026/27: {FEWER}")
        self.assertEqual(paragraphs[-1], f"{REBUILD} the league back. {LATER} {STEPS}")

    def test_every_copy_damaged_and_missing_gets_no_command(self) -> None:
        refused = [_refused(league, check=comparison.UNREADABLE, sentences=BROKEN, no_copy=True) for league in (39, 40)]
        message = _message(*refused)
        self.assertNotIn("rebuild-football", message)
        self.assertTrue(message.endswith("\n\nWaiting won't mend this. Please ask Claude."))

    def test_the_longest_fits_in_a_telegram_message(self) -> None:
        sentences = (
            "158 games that had a result no longer have one. "
            f"The new download has 1234 games with a result, and ours has 1392. ({LOG_SAYS_WHY})"
        )
        refused = [
            _refused(league, season, sentences=sentences, night=10 + n, no_copy=n % 2 == 0)
            for n, (league, season) in enumerate([(357, 2019), (39, 2026), (357, 2026), (40, 2019), (135, 2026)] * 3)
        ]
        self.assertLess(len(_message(*refused, others=999, several_seasons=True)), 4096)


# --- Which night it is, and when it is over ------------------------------------------------------

_TICKS = itertools.count()


def _at(day: int, hour: int, minute: int = 0) -> datetime:
    """A time in Spain, in September 2026."""
    return datetime(2026, 9, day, hour, minute, tzinfo=MADRID)


def _pull(when: datetime, league: int = 39, season: int = 2026) -> str:
    return f"league={league}/season={season}/pulled_at={when.astimezone(UTC):%Y%m%dT%H%M%SZ}"


def _run(
    when: datetime,
    outcome: str,
    *,
    pull: str | None = None,
    batch: uuid.UUID | None = None,
    league: int = 39,
    season: int = 2026,
) -> str:
    """A PipelineRun: "refused", "loaded" or "down" (the supplier didn't answer). Returns its pull id."""
    pull_id = pull or ("" if outcome == "down" else _pull(when, league, season))
    failures = []
    if outcome == "refused":
        failures = [{"tool": comparison.TOOL, "check": comparison.FEWER_GAMES, "detail": FEWER}]
    run = PipelineRun.objects.create(
        league_id=league,
        season_year=season,
        status=PipelineRun.Status.SUCCESS if outcome == "loaded" else PipelineRun.Status.FAILED,
        pull_id=pull_id,
        rows=380 if outcome == "loaded" else None,
        failures=failures,
        batch_id=batch or uuid.uuid4(),
    )
    PipelineRun.objects.filter(pk=run.pk).update(started_at=when)  # auto_now_add can't be given a time
    return pull_id


def _create_publish_log() -> None:
    """Inside the test's transaction, so that it goes with the test."""
    with connection.cursor() as cursor:
        cursor.execute("CREATE SCHEMA IF NOT EXISTS serving")
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS serving.publish_log ("
            " id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id text NOT NULL,"
            " finished_at timestamptz NOT NULL DEFAULT now(), rows jsonb NOT NULL, seconds double precision NOT NULL,"
            " dbt_seconds double precision, copy_seconds double precision)"
        )


def _log_publish(batch_id: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES (%s, '{}', 1)", [batch_id])


class ReadingRunsTests(TestCase):
    def test_the_reason_is_the_comparisons_first_sentences(self) -> None:
        refusal = {"tool": comparison.TOOL, "check": comparison.FEWER_GAMES, "detail": FEWER}
        second = {"tool": comparison.TOOL, "check": comparison.NOT_PUT_BACK, "detail": "No copy."}
        other = {"tool": "soda", "check": "no_rows", "detail": "0 fixtures"}
        for failures, expected, left in (
            ([], "", False),
            ([other], "", False),
            ([refusal], FEWER, False),
            ([refusal, second], FEWER, True),
        ):
            with self.subTest(failures=failures):
                run = PipelineRun(failures=failures)
                self.assertEqual((reason(run), not_put_back(run)), (expected, left))


class NightTests(TestCase):
    def test_three_refreshes_in_one_afternoon_are_one_night(self) -> None:
        pulls = [_run(_at(1, hour), "refused") for hour in (15, 16, 17)]
        self.assertEqual(nights_refused(39, 2026, pulls[-1]), 1)

    def test_a_run_over_midnight_is_one_night(self) -> None:
        _run(_at(1, 23, 50), "refused")
        last = _run(_at(2, 0, 10), "refused")
        self.assertEqual(nights_refused(39, 2026, last), 1)

    def test_noon_in_spain_starts_the_next_night(self) -> None:
        _run(_at(1, 11, 59), "refused")
        last = _run(_at(1, 12, 1), "refused")
        self.assertEqual(nights_refused(39, 2026, last), 2)

    def test_each_night_counts(self) -> None:
        pulls = [_run(_at(day, 23, 45), "refused") for day in (1, 2, 3, 4)]
        self.assertEqual([nights_refused(39, 2026, pull) for pull in pulls], [1, 2, 3, 4])

    def test_a_download_that_loaded_starts_the_count_again(self) -> None:
        _run(_at(1, 23, 45), "refused")
        _run(_at(2, 23, 45), "loaded")
        self.assertEqual(nights_refused(39, 2026, _run(_at(3, 23, 45), "refused")), 1)

    def test_a_supplier_that_was_down_neither_counts_nor_starts_again(self) -> None:
        _run(_at(1, 23, 45), "refused")
        _run(_at(2, 23, 45), "down")
        self.assertEqual(nights_refused(39, 2026, _run(_at(3, 23, 45), "refused")), 2)

    def test_a_rebuild_between_two_nights_changes_nothing(self) -> None:
        copy = _run(_at(1, 23, 45), "loaded")
        _run(_at(2, 23, 45), "refused")
        _run(_at(3, 10), "loaded", pull=copy)  # make rebuild-football: no download
        self.assertEqual(nights_refused(39, 2026, _run(_at(3, 23, 45), "refused")), 2)

    def test_another_league_or_season_does_not_count(self) -> None:
        _run(_at(1, 23, 45), "refused", league=40)
        _run(_at(1, 23, 45), "refused", season=2019)
        self.assertEqual(nights_refused(39, 2026, _run(_at(2, 23, 45), "refused")), 1)


class OverTests(TestCase):
    def setUp(self) -> None:
        _leagues()
        _create_publish_log()

    def published(self, when: datetime, outcome: str = "loaded", **kwargs: Any) -> str:
        batch = uuid.uuid4()
        pull = _run(when, outcome, batch=batch, **kwargs)
        _log_publish(str(batch))
        return pull

    def test_after_a_refusal(self) -> None:
        self.published(_at(1, 23, 45))
        _run(_at(2, 23, 45), "refused")
        self.assertTrue(is_over(39, 2026, self.published(_at(3, 23, 45))))

    def test_said_once(self) -> None:
        _run(_at(1, 23, 45), "refused")
        self.published(_at(2, 23, 45))
        self.assertFalse(is_over(39, 2026, self.published(_at(3, 23, 45))))

    def test_nothing_was_refused(self) -> None:
        self.published(_at(1, 23, 45))
        self.assertFalse(is_over(39, 2026, self.published(_at(2, 23, 45))))

    def test_a_failed_publish_puts_the_end_off_by_a_night(self) -> None:
        _run(_at(1, 23, 45), "refused")
        _run(_at(2, 23, 45), "loaded")  # not published
        self.assertTrue(is_over(39, 2026, self.published(_at(3, 23, 45))))

    def test_a_rebuild_that_published_it_does_not_hide_the_end(self) -> None:
        _run(_at(1, 23, 45), "refused")
        unpublished = _run(_at(2, 23, 45), "loaded")
        self.published(_at(3, 10), pull=unpublished)  # make rebuild-football
        self.assertTrue(is_over(39, 2026, self.published(_at(3, 23, 45))))

    def test_another_league_does_not_count(self) -> None:
        _run(_at(1, 23, 45), "refused", league=40)
        self.assertFalse(is_over(39, 2026, self.published(_at(2, 23, 45))))

    def test_the_words(self) -> None:
        self.assertEqual(
            over_message([(39, 2026), (39, 2010), (357, 2026)]),
            "Premier League 2026/27 is updating again.\n"
            "Premier League 2010/11 was updated.\n"
            "League of Ireland 2026 is updating again.",
        )


# --- The command --------------------------------------------------------------------------------


class CommandMessageTests(TestCase):
    """run_football_pipeline with the supplier, the store, the publish and Telegram as stand-ins."""

    def setUp(self) -> None:
        _leagues()
        _create_publish_log()
        self.answers: dict[int, str] = {}
        self.publishes = True
        self.now = _at(1, 23, 45)
        self.sent: list[str] = []
        self.stage = self._patch("football.stages.run_or_raise", side_effect=self._stage)
        self._patch("data.publishing.publish", side_effect=self._publish)
        self._patch("football.notify.notify", side_effect=self.sent.append)
        self._patch("football.object_store.get_s3_client")
        self._patch("football.retention.prune_raw", return_value=[])
        self._patch("django.utils.timezone.now", side_effect=lambda: self.now)
        self.push = self._patch("football.heartbeat.push")
        self._patch("football.gates.run_freshness", return_value=Mock(status="pass"))
        self._patch_env("DAGSTER_HOME", "")

    def _patch(self, target: str, **kwargs: Any) -> Mock:
        patcher = patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _patch_env(self, name: str, value: str) -> None:
        patcher = patch.dict("os.environ", {name: value})
        patcher.start()
        self.addCleanup(patcher.stop)

    def _stage(self, league: int, season: int, **_kwargs: Any) -> StageResult:
        answer = self.answers.get(league, "full")
        if answer == "down":
            raise RuntimeError("no answer from the supplier")
        failures = []
        if answer in ("refused", "no copy"):
            failures = [GateFailure(comparison.TOOL, comparison.FEWER_GAMES, FEWER)]
        if answer == "no copy":
            failures.append(GateFailure(comparison.TOOL, comparison.NOT_PUT_BACK, "No copy."))
        if answer == "empty":
            return StageResult(
                league, season, Source.API, 0, False, pull_id=_pull(self.now, league, season), empty=True
            )
        result = StageResult(
            league, season, Source.API, 380, not failures, failures, pull_id=_pull(self.now, league, season)
        )
        if failures:
            raise GatesFailed(result)
        return result

    def _publish(self, run_id: str) -> Any:
        if not self.publishes:
            return _published(failures=[GateFailure("dbt", "fct_matches", "boom")])
        _log_publish(run_id)
        return _published()

    def night(self, day: int, *args: str, leagues: tuple[int, ...] = (39, 140), **answers: str) -> list[str]:
        """One nightly run on that day of September; what was sent."""
        self.now = _at(day, 23, 45)
        self.answers = {int(league.removeprefix("l")): answer for league, answer in answers.items()}
        self.sent.clear()
        options = ["--scheduled", *args]
        for league in leagues:
            options += ["--league", str(league)]
        try:
            call_command("run_football_pipeline", *options, stdout=StringIO())
        except CommandError:
            pass
        return list(self.sent)

    def test_a_refused_nightly_run_is_told_and_still_fails(self) -> None:
        self.answers = {39: "refused"}
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            call_command("run_football_pipeline", "--scheduled", "--league", "39", stdout=StringIO())
        self.assertEqual(self.sent, [_one(FEWER, FIRST)])
        self.push.assert_called_once_with("down", "1 league-season(s) failed")

    def test_a_run_by_hand_is_not_the_nightly_one(self) -> None:
        self.answers = {39: "refused"}
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", "--league", "39", "--league", "140", stdout=StringIO())
        self.assertEqual(len(self.sent), 1)
        self.assertIn("The other league is fine.", self.sent[0])
        self.assertIn("Nothing to do: tonight's update tries again.", self.sent[0])

    def test_no_copy_reaches_the_message(self) -> None:
        (message,) = self.night(1, l39="no copy")
        self.assertIn(NO_COPY, message)
        self.assertIn("make rebuild-football", message)

    def test_a_refusal_and_another_failure_are_one_message(self) -> None:
        (message,) = self.night(1, leagues=(39, 140, 40), l39="refused", l140="down")
        other = alert_text("mgmt_cmd_run_football_pipeline", {(140, 2026): "no answer from the supplier"}, 3)
        self.assertEqual(message, f"{_one(FEWER, FIRST)}\n\n{other}")

    def test_no_league_is_called_fine_when_the_publish_failed(self) -> None:
        self.publishes = False
        (message,) = self.night(1, l39="refused")
        self.assertEqual(message, _one(FEWER, FIRST))

    def test_an_accept_run_for_a_season_without_a_copy(self) -> None:
        look = f"Nothing was accepted. Before you try again, please look at what is missing: {G}"
        for check, sentences, have_copy, middle, ending in (
            (comparison.UNDER_ACCEPTED, UNDER, False, UNCHANGED, NO_SEASON),
            (comparison.EMPTY, "The new download is empty.", False, UNCHANGED, NO_SEASON),
            (comparison.UNDER_ACCEPTED, UNDER, True, SHOWS, look),
        ):
            with self.subTest(check, have_copy=have_copy):
                failures = [GateFailure(comparison.TOOL, check, sentences)]
                result = StageResult(39, 2026, Source.API, 12, False, failures, have_copy=have_copy)
                self.stage.side_effect = GatesFailed(result)
                self.sent.clear()
                options = ["--league", "39", "--season", "2026", "--accept-games", "171"]
                with self.assertRaises(CommandError):
                    call_command("run_football_pipeline", *options, stdout=StringIO())
                self.assertEqual(self.sent, [_one(sentences, ending, middle=middle)])

    def test_no_league_is_called_fine_or_updated_when_nothing_was_published(self) -> None:
        head = "Premier League 2026/27 wasn't updated."
        for answer, middle in (("refused", SHOWS), ("no copy", NO_COPY)):
            with self.subTest(answer):
                PipelineRun.objects.all().delete()
                (message,) = self.night(1, l39=answer, l140="empty")
                self.assertEqual(message.split("\n\n")[:2], [head, f"{FEWER} {middle}"])
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM serving.publish_log")
            self.assertEqual(cursor.fetchone(), (0,))

    def test_no_league_is_called_fine_or_updated_when_one_had_no_data(self) -> None:
        head = "Premier League 2026/27 wasn't updated."
        for answer, middle in (("refused", SHOWS), ("no copy", NO_COPY)):
            with self.subTest(answer):
                PipelineRun.objects.all().delete()
                (message,) = self.night(1, leagues=(39, 140, 40), l39=answer, l40="empty")
                self.assertEqual(message.split("\n\n")[:2], [head, f"{FEWER} {middle}"])

    def test_the_owner_is_told_before_the_closing_note(self) -> None:
        self.night(1, l39="refused")
        with patch("football.gates.run_freshness", side_effect=RuntimeError("no data file")):
            for day, answers, start in (
                (2, {39: "refused"}, "Premier League 2026/27 wasn't updated."),
                (3, {}, "Premier League 2026/27 is updating again."),
            ):
                self.now, self.answers = _at(day, 23, 45), answers
                self.sent.clear()
                with self.assertRaisesMessage(RuntimeError, "no data file"):
                    call_command("run_football_pipeline", "--scheduled", "--league", "39", stdout=StringIO())
                self.assertEqual(len(self.sent), 1)
                self.assertTrue(self.sent[0].startswith(start), self.sent[0])

    def test_a_run_of_several_seasons(self) -> None:
        (message,) = self.night(1, "--season", "2026", "--season", "2019", leagues=(39,), l39="refused")
        self.assertIn("2 seasons weren't updated.", message)

    def test_it_says_once_when_it_is_over(self) -> None:
        self.assertEqual(self.night(1, l39="refused"), [_one_of_two(FIRST)])
        second = self.night(2, l39="refused")
        self.assertEqual(len(second), 1)
        self.assertIn("This is the second night.", second[0])
        self.assertEqual(self.night(3), ["Premier League 2026/27 is updating again."])
        self.assertEqual(self.night(4), [])

    def test_the_end_is_told_when_another_league_failed_in_the_same_run(self) -> None:
        self.night(1, l39="refused")
        sent = self.night(2, l140="down")
        self.assertEqual(sent[-1], "Premier League 2026/27 is updating again.")
        self.assertEqual(len(sent), 2)
        self.assertTrue(sent[0].startswith("Football pipeline failed"))

    def test_a_supplier_that_was_down_in_between_does_not_hide_the_end(self) -> None:
        self.night(1, l39="refused")
        self.night(2, l39="down")
        self.assertEqual(self.night(3), ["Premier League 2026/27 is updating again."])

    def test_a_failed_publish_puts_the_end_off_by_a_night(self) -> None:
        self.night(1, l39="refused")
        self.publishes = False
        self.assertEqual(self.night(2), [])  # publishing.publish, a stand-in here, sends its own alert
        self.publishes = True
        self.assertEqual(self.night(3), ["Premier League 2026/27 is updating again."])

    def test_a_rebuild_weeks_later_says_nothing(self) -> None:
        self.night(1, leagues=(39,))
        copy = PipelineRun.objects.get().pull_id
        self.night(2, leagues=(39,), l39="refused")

        def rebuild(league: int, season: int, **_kwargs: Any) -> StageResult:
            return StageResult(league, season, Source.RAW, 380, True, pull_id=copy)

        self.stage.side_effect = rebuild
        self.now = _at(28, 10)
        self.sent.clear()
        with patch(
            "data.management.commands.rebuild_football_from_storage._has_passed_pull",
            side_effect=lambda league, season: (league, season) == (39, 2026),
        ):
            call_command("rebuild_football_from_storage", stdout=StringIO())
        self.assertEqual(self.sent, [])
        self.stage.side_effect = self._stage
        self.assertEqual(self.night(29, leagues=(39,)), ["Premier League 2026/27 is updating again."])

    def test_a_run_from_storage_says_nothing(self) -> None:
        self.night(1, l39="refused")
        self.now = _at(2, 10)
        self.answers = {}
        self.sent.clear()
        call_command("run_football_pipeline", "--from-storage", "--league", "39", stdout=StringIO())
        self.assertEqual(self.sent, [])

    def test_a_check_only_run_sends_nothing(self) -> None:
        refused = StageResult(39, 2026, Source.API, 12, False, [GateFailure("comparison", "x", FEWER)])
        with (
            patch("football.stages.run_league_season", return_value=refused),
            self.assertRaises(CommandError),
        ):
            call_command("run_football_pipeline", "--check-only", "--league", "39", stdout=StringIO())
        self.assertEqual(self.sent, [])

    def test_trouble_writing_the_message_still_sends_the_plain_alert(self) -> None:
        with (
            patch("data.run_message.failure_message", side_effect=RuntimeError("odd")),
            self.assertLogs("data.batch_runner", "ERROR"),
        ):
            (message,) = self.night(1, l39="refused")
        self.assertTrue(message.startswith("Football pipeline failed"))

    def test_trouble_telling_that_it_is_over_is_said(self) -> None:
        with (
            patch("data.run_message.over_pairs", side_effect=RuntimeError("odd")),
            self.assertLogs("data.batch_runner", "ERROR") as logs,
        ):
            (message,) = self.night(1)
        self.assertEqual(
            message, "Football pipeline: couldn't tell whether a refused league is updating again. The log says why."
        )
        self.assertIn("RuntimeError: odd", logs.output[0])  # the error stays in the log


def _one_of_two(ending: str) -> str:
    return f"Premier League 2026/27 wasn't updated. The other league is fine.\n\n{FEWER} {SHOWS}\n\n{ending}"


class GuideTests(TestCase):
    def test_the_message_links_to_a_section_that_exists(self) -> None:
        path, anchor = GUIDE.split("/blob/main/")[1].split("#")
        text = (Path(__file__).parents[3] / path).read_text()
        headings = [
            re.sub(r"[^a-z0-9 -]", "", line.lstrip("# ").strip().lower()).replace(" ", "-")
            for line in text.splitlines()
            if line.startswith("#")
        ]
        self.assertIn(anchor, headings)
