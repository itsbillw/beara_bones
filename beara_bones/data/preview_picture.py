"""Draws the picture that apps show with a link to the football page, 1200 by 630 pixels.

Most people see it about 400 pixels wide, on a phone: hence the large lettering. data/preview_facts.py says what
each picture shows; to add a kind, add its facts there and a function here, and name it in paint().
"""

import io
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations_with_replacement, pairwise
from math import ceil, floor, hypot
from pathlib import Path
from typing import assert_never

from PIL import Image, ImageDraw, ImageFont

from .headlines import Words, number
from .preview_facts import GAMES, ROWS, Bars, Club, Dots, Facts, Games, Lines, Series, Table

WIDTH, HEIGHT = 1200, 630
LEFT, RIGHT = 48, WIDTH - 48
ROOM = RIGHT - LEFT
# Everything is drawn larger and then shrunk, which smooths the edges: Pillow's own lines have steps.
SCALE = 2

BACKGROUND = "#10191a"
INK = "#efefef"
SMALL_INK = "#a9b6b8"
GRID = "#26353a"
OTHERS = "#3a4a4e"  # the lines without a name
DOTS = "#5b6c71"  # and the dots: one alone is harder to see than a line
NAMED = ("#338ced", "#e76624", "#00a888")  # apart for people who are colour-blind too

# Inter, cut to the letters of European names (U+0020-024F, U+1E00-1EFF) and our own punctuation.
FONTS = Path(__file__).parent / "fonts"
MEDIUM, BOLD = "Inter-Medium.otf", "Inter-Bold.otf"
CAPITALS = 0.727  # the height of Inter's capitals and figures, for a size of 1

# Shrunk to 400 wide, 42 is 14, 30 is 10 and 24 is 8.
HEADLINE, HEADLINE_ON_MORE_LINES = 52, 42
DATA, TABLE_DATA, GAME_DATA = 30, 34, 28
LABEL, SMALL = 26, 24

SITE = "itsbillw.eu"
NAMES_WIDTH = 420  # the most that the names beside a chart get; the chart has the rest
TABLE_NAMES_WIDTH = 480
NAMES_APART = 40
BEST = ("Best attack", "Best defence", "Best attack and defence")  # each has the colour of NAMED in its place


@dataclass(frozen=True)
class TextBox:
    """Where a text was drawn, for the tests."""

    text: str
    size: int
    left: float
    top: float
    right: float
    bottom: float


@lru_cache
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    # Pillow's other engine needs FriBiDi, a library of the computer's own, which the Pi may not have.
    return ImageFont.truetype(FONTS / weight, size * SCALE, layout_engine=ImageFont.Layout.BASIC)


def _width(text: str, size: int, weight: str = BOLD) -> float:
    return font(weight, size).getlength(text) / SCALE


def _cut(text: str, size: int, room: float, weight: str = BOLD) -> str:
    """The text, or as much of it as fits, with "…"."""
    if _width(text, size, weight) <= room:
        return text
    while text and _width(text + "\u2026", size, weight) > room:
        text = text[:-1].rstrip()
    return text + "\u2026"


class Canvas:
    """The picture being drawn. Places and sizes are in pixels of the finished picture."""

    def __init__(self) -> None:
        self.texts: list[TextBox] = []
        self._image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), BACKGROUND)
        self._draw = ImageDraw.Draw(self._image)

    def text(
        self, text: str, x: float, y: float, size: int, *, weight: str = BOLD, colour: str = INK, align: str = "left"
    ) -> None:
        """`y` is the middle of the capitals, so that a name, a figure and a dot beside it line up."""
        letters = font(weight, size)
        at = (x * SCALE, (y + size * CAPITALS / 2) * SCALE)
        anchor = {"left": "ls", "middle": "ms", "right": "rs"}[align]
        self._draw.text(at, text, fill=colour, font=letters, anchor=anchor)
        left, top, right, bottom = self._draw.textbbox(at, text, font=letters, anchor=anchor)
        self.texts.append(TextBox(text, size, left / SCALE, top / SCALE, right / SCALE, bottom / SCALE))

    def line(self, points: list[tuple[float, float]], colour: str, width: float) -> None:
        scaled = [(x * SCALE, y * SCALE) for x, y in points]
        self._draw.line(scaled, fill=colour, width=round(width * SCALE), joint="curve")

    def disc(self, x: float, y: float, radius: float, colour: str | tuple[int, int, int]) -> None:
        self._draw.circle((x * SCALE, y * SCALE), radius * SCALE, fill=colour)

    def bar(self, left: float, y: float, width: float, height: float, colour: str) -> None:
        """`y` is its middle."""
        box = (left * SCALE, (y - height / 2) * SCALE, (left + width) * SCALE, (y + height / 2) * SCALE)
        self._draw.rectangle(box, fill=colour)

    def badge(self, club: Club, x: float, y: float, radius: float) -> None:
        """A disc in the club's colour with its code, which gets smaller if it is too wide for the disc."""
        size = SMALL  # it may go under 24, the least for all other words: the club's whole name is always beside it
        while hypot(_width(club.code, size), size * CAPITALS) / 2 > radius - 2:
            size -= 1
        self.disc(x, y, radius, club.colour)
        self.text(club.code, x, y, size, align="middle")

    def picture(self) -> Image.Image:
        return self._image.reduce(SCALE)


def _on_lines(text: str, count: int, size: int) -> list[str]:
    """The text on so many lines, as even as can be."""
    words = text.split()
    ways = [
        [" ".join(words[start:end]) for start, end in pairwise((0, *breaks, len(words)))]
        for breaks in combinations_with_replacement(range(1, len(words) + 1), count - 1)
    ]
    return min(ways, key=lambda lines: max(_width(line, size) for line in lines))


def _headline(canvas: Canvas, text: str) -> float:
    """The headline on one line, or smaller on two or three. Returns where it ends."""
    size, lines = HEADLINE, [text]
    for count in (2, 3):
        if all(_width(line, size) <= ROOM for line in lines):
            break
        size = HEADLINE_ON_MORE_LINES
        lines = _on_lines(text, count, size)
    y = 84 + size * CAPITALS / 2
    for i, line in enumerate(lines):
        canvas.text(_cut(line, size, ROOM), LEFT, y + i * 48, size)
    return y + (len(lines) - 1) * 48 + size * CAPITALS / 2


def _frame(canvas: Canvas, words: Words) -> float:
    """What is on every picture. Returns where the headline ends."""
    label = _cut(words.label, LABEL, ROOM, MEDIUM)
    canvas.text(label, LEFT, 54, LABEL, weight=MEDIUM, colour=SMALL_INK)
    canvas.text(SITE, RIGHT, 582, SMALL, align="right")
    when = _cut(words.when, SMALL, ROOM - _width(SITE, SMALL) - 40, MEDIUM)
    canvas.text(when, LEFT, 582, SMALL, weight=MEDIUM, colour=SMALL_INK)
    return _headline(canvas, words.headline)


def _ticks(facts: Lines, lowest: int, highest: int) -> list[int]:
    """The values that get a grid line: six at most if they are points."""
    if facts.places:
        return [1, *range(5, facts.places + 1, 5)]
    step = next(step for step in (1, 2, 5, 10, 20, 50, 100) if (highest - lowest) / step < 6)
    return list(range(-(-lowest // step) * step, highest + 1, step))  # from the first step above the lowest


def _apart(heights: list[float], top: float, bottom: float) -> list[float]:
    """These heights, which are in order, moved until they are NAMES_APART and none is past the bottom."""
    placed: list[float] = []
    for height in heights:
        placed.append(max(height, placed[-1] + NAMES_APART if placed else top))
    for i in reversed(range(len(placed))):
        placed[i] = min(placed[i], placed[i + 1] - NAMES_APART if i + 1 < len(placed) else bottom)
    return placed


def _lines(canvas: Canvas, facts: Lines, top: float) -> None:
    if facts.note:
        canvas.text(_cut(facts.note, DATA, ROOM, MEDIUM), LEFT, top + 34, DATA, weight=MEDIUM)
        top += 44
    top, bottom = top + 50, 508.0
    values = [value for series in facts.series for value in series.values if value is not None]
    lowest, highest = (1, max(2, facts.places)) if facts.places else (min(0, *values), max(1, *values))
    ticks = _ticks(facts, lowest, highest)
    steps = max(len(series.values) for series in facts.series) - 1

    named = [series for series in facts.series if series.name]
    names = [_cut(series.name, DATA, NAMES_WIDTH) for series in named]
    left = LEFT + max(_width(number(value), SMALL, MEDIUM) for value in ticks) + 12
    right = names_left = float(RIGHT)
    if named:
        labels_width = max(_width(series.label, DATA) for series in named)
        names_left = RIGHT - labels_width - 24 - max(_width(name, DATA) for name in names)
        right = names_left - 60

    def height(value: int) -> float:
        share = (value - lowest) / (highest - lowest)
        return top + (bottom - top) * (share if facts.places else 1 - share)  # first place is at the top

    def points(series: Series) -> list[tuple[float, float]]:
        # Nobody has a place at the start, so the line begins level with the first one, as on the page.
        first = next(value for value in series.values if value is not None)
        return [
            (left + (right - left) * k / steps, height(first if value is None else value))
            for k, value in enumerate(series.values)
        ]

    for value in ticks:
        y = height(value)
        canvas.line([(left, y), (right, y)], GRID, 1.5)
        canvas.text(number(value), left - 12, y, SMALL, weight=MEDIUM, colour=SMALL_INK, align="right")
    canvas.text(facts.start, left, bottom + 32, SMALL, weight=MEDIUM, colour=SMALL_INK)
    canvas.text(facts.end, right, bottom + 32, SMALL, weight=MEDIUM, colour=SMALL_INK, align="right")

    for series in facts.series:
        if not series.name:
            canvas.line(points(series), OTHERS, 2)
    for series, colour in reversed(list(zip(named, NAMED, strict=False))):  # the first one on top
        canvas.line(points(series), colour, 5)

    ends = [points(series)[-1] for series in named]
    from_the_top = sorted(range(len(named)), key=lambda i: ends[i][1])  # level ones stay in the order they came
    for i, y in zip(from_the_top, _apart([ends[i][1] for i in from_the_top], top, bottom), strict=True):
        dot = names_left - 20
        canvas.line([ends[i], (dot, y)], NAMED[i], 2)
        canvas.disc(dot, y, 8, NAMED[i])
        canvas.text(names[i], names_left, y, DATA)
        canvas.text(named[i].label, RIGHT, y, DATA, align="right")


def _table(canvas: Canvas, facts: Table, top: float) -> None:
    disc, name = LEFT + 76, LEFT + 128
    played, difference, points = 820, 1030, RIGHT  # the right edge of each column of numbers
    bottom = 562
    pitch = min(74, (bottom - top - 54) / ROWS)
    y = bottom - ROWS * pitch
    for text, x, align in (
        ("Club", name, "left"),
        ("Played", played, "right"),
        ("Goal difference", difference, "right"),
        ("Points", points, "right"),
    ):
        canvas.text(text, x, y - 20, SMALL, weight=MEDIUM, colour=SMALL_INK, align=align)
    canvas.line([(LEFT, y), (RIGHT, y)], GRID, 1.5)
    for i, row in enumerate(facts.rows):
        middle = y + (i + 0.5) * pitch
        if i:  # from the name on, because it would touch the discs
            canvas.line([(name, y + i * pitch), (RIGHT, y + i * pitch)], GRID, 1.5)
        canvas.text(str(row.place), LEFT + 10, middle, TABLE_DATA, align="middle")
        canvas.badge(row.club, disc, middle, pitch / 2 - 2.5)
        canvas.text(_cut(row.club.name, TABLE_DATA, TABLE_NAMES_WIDTH), name, middle, TABLE_DATA)
        canvas.text(str(row.played), played, middle, TABLE_DATA, weight=MEDIUM, align="right")
        plus = "+" if row.difference > 0 else ""
        canvas.text(plus + number(row.difference), difference, middle, TABLE_DATA, weight=MEDIUM, align="right")
        canvas.text(number(row.points), points, middle, TABLE_DATA, align="right")


def _games(canvas: Canvas, facts: Games, top: float) -> None:
    top, bottom = top + 22, 562
    pitch = (bottom - top) / GAMES
    radius = min(32, pitch / 2 - 1.5)
    centre = WIDTH / 2
    # How far from the centre the discs and the names begin. A long name moves the names closer to the discs: the
    # longest just fits beside "Wed 30 May".
    to_discs = max((_width(game.middle, GAME_DATA) for game in facts.games), default=0) / 2 + 12
    longest = max((_width(club.name, GAME_DATA) for game in facts.games for club in (game.home, game.away)), default=0)
    closest = to_discs + 2 * radius + 8
    to_names = max(closest, min(closest + 8, ROOM / 2 - longest))
    for i, game in enumerate(facts.games):
        y = top + (i + 0.5) * pitch
        canvas.text(game.middle, centre, y, GAME_DATA, align="middle")
        for club, way, align in ((game.home, -1, "right"), (game.away, 1, "left")):
            canvas.badge(club, centre + way * (to_discs + radius), y, radius)
            name = _cut(club.name, GAME_DATA, ROOM / 2 - to_names)
            canvas.text(name, centre + way * to_names, y, GAME_DATA, align=align)
            if i:  # from the name on, because it would touch the discs
                between = y - pitch / 2
                canvas.line([(centre + way * to_names, between), (centre + way * ROOM / 2, between)], GRID, 1.5)
    if facts.more:
        words = f"and {facts.more} more"
        canvas.text(words, centre, 582, SMALL, weight=MEDIUM, colour=SMALL_INK, align="middle")


def _scale(values: list[float]) -> list[float]:
    """The goals per game that get a grid line: seven at most, and the first and the last are the axis's ends."""
    lowest, highest = min(values), max(values)
    step = next(step for step in (0.5, 1, 2, 5, 10, 20, 50) if (highest - lowest) / step < 5)
    first = floor(lowest / step)
    last = max(ceil(highest / step), first + 1)
    return [n * step for n in range(first, last + 1)]


def _best_at(facts: Dots) -> dict[int, list[tuple[float, float, str]]]:
    """The named clubs by what they are best at (the place in BEST), from the top of the chart down."""
    most = max(scored for scored, _ in facts.dots)
    fewest = min(conceded for _, conceded in facts.dots)
    groups: dict[int, list[tuple[float, float, str]]] = {}
    for scored, conceded, name in sorted(facts.named, key=lambda dot: (dot[1], -dot[0])):
        best = 0 if conceded > fewest else 1 if scored < most else 2
        groups.setdefault(best, []).append((scored, conceded, name))
    return groups


def _dots(canvas: Canvas, facts: Dots, top: float) -> None:
    across_words, down_words = "Goals scored per game", "Goals conceded per game"
    canvas.text(down_words, LEFT, top + 34, SMALL, weight=MEDIUM, colour=SMALL_INK)
    top, bottom = top + 68, 508
    across, down = (_scale([dot[i] for dot in facts.dots]) for i in (0, 1))

    groups = _best_at(facts)
    widths = [_width(BEST[best], SMALL, MEDIUM) for best in groups]
    widths += [_width(_cut(name, DATA, NAMES_WIDTH), DATA) for clubs in groups.values() for _, _, name in clubs]
    names_left = RIGHT - max(widths, default=0)
    left = LEFT + max(_width(f"{value:.1f}", SMALL, MEDIUM) for value in down) + 24
    right = min(names_left - 60, RIGHT - _width(across_words, SMALL, MEDIUM) - 44)

    def at(scored: float, conceded: float) -> tuple[float, float]:
        x = left + (right - left) * (scored - across[0]) / (across[-1] - across[0])
        y = top + (bottom - top) * (conceded - down[0]) / (
            down[-1] - down[0]
        )  # few conceded at the top, as on the page
        return x, y

    for value in down:
        y = at(across[0], value)[1]
        canvas.line([(left, y), (right, y)], GRID, 1.5)
        canvas.text(f"{value:.1f}", left - 24, y, SMALL, weight=MEDIUM, colour=SMALL_INK, align="right")
    for value in across:
        x = at(value, down[0])[0]
        canvas.line([(x, top), (x, bottom)], GRID, 1.5)
        canvas.text(f"{value:.1f}", x, bottom + 32, SMALL, weight=MEDIUM, colour=SMALL_INK, align="middle")
    canvas.text(across_words, RIGHT, bottom + 32, SMALL, weight=MEDIUM, colour=SMALL_INK, align="right")
    for dot in facts.dots:
        canvas.disc(*at(*dot), 10, DOTS)

    # The names stand on the right, each joined to its dot by a thin line, with what they are best at above them.
    wanted = []
    for clubs in groups.values():
        heights = [at(scored, conceded)[1] for scored, conceded, _ in clubs]
        wanted += [heights[0] - NAMES_APART, *heights]
    rows = iter(_apart(wanted, top, bottom))
    for best, clubs in groups.items():
        canvas.text(BEST[best], names_left, next(rows), SMALL, weight=MEDIUM, colour=SMALL_INK)
        for scored, conceded, name in clubs:
            y = next(rows)
            canvas.line([at(scored, conceded), (names_left - 14, y)], NAMED[best], 2)
            canvas.text(_cut(name, DATA, NAMES_WIDTH), names_left, y, DATA)
    for best, clubs in groups.items():  # over every line
        for scored, conceded, _ in clubs:
            canvas.disc(*at(scored, conceded), 14, NAMED[best])


def _bars(canvas: Canvas, facts: Bars, top: float) -> None:
    top, bottom = top + 22, 562
    pitch = (bottom - top) / ROWS
    radius = min(34.5, pitch / 2 - 2.5)  # the table's at most
    name = LEFT + 2 * radius + 18
    names = [_cut(club.name, TABLE_DATA, TABLE_NAMES_WIDTH) for club, _, _ in facts.bars]
    left = name + max(_width(text, TABLE_DATA) for text in names) + 28
    right = RIGHT - max(_width(str(rating), TABLE_DATA) for _, rating, _ in facts.bars) - 28
    for i, (club, rating, share) in enumerate(facts.bars):
        y = top + (i + 0.5) * pitch
        canvas.badge(club, LEFT + radius, y, radius)
        canvas.text(names[i], name, y, TABLE_DATA)
        canvas.bar(left, y, (right - left) * share, 26, NAMED[0])
        canvas.text(str(rating), RIGHT, y, TABLE_DATA, align="right")


def paint(words: Words, facts: Facts) -> Canvas:
    """The picture before it is made into a file, with Canvas.texts for the tests."""
    canvas = Canvas()
    top = _frame(canvas, words)
    match facts:
        case Lines():
            _lines(canvas, facts, top)
        case Table():
            _table(canvas, facts, top)
        case Games():
            _games(canvas, facts, top)
        case Dots():
            _dots(canvas, facts, top)
        case Bars():
            _bars(canvas, facts, top)
        case None:
            pass
        case _:
            assert_never(facts)  # a picture with nothing drawn on it would go unnoticed
    return canvas


def draw(words: Words, facts: Facts) -> bytes:
    """The picture as a JPEG."""
    out = io.BytesIO()
    paint(words, facts).picture().save(out, "JPEG", quality=90, subsampling=0, optimize=True)
    return out.getvalue()
