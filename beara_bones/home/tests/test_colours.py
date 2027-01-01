"""The coloured words and the plain text on both About pages can be read, also where the glows are strongest.

Worked out from the style sheets, as the browser's accessibility check can't be relied on for blended text. Large
text needs 3 to 1, and small text 4.5 to 1 (WCAG 2.2, 1.4.3).
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

CSS = Path(__file__).resolve().parents[1] / "static" / "home" / "css"
THEMES = ("light", "dark")
STEPS = 50

type RGB = tuple[float, float, float]

# "var(--a)", or "color-mix(in srgb, var(--a) 35%, var(--b))", and where on the blend it is.
COLOUR = r"(?:color-mix\(\s*in srgb,\s*var\((--[\w-]+)\) ([\d.]+)%,\s*var\((--[\w-]+)\)\s*\)|var\((--[\w-]+)\))"
STOP = re.compile(COLOUR + r"(?: ([\d.]+)%)?")


def find(pattern: str, text: str) -> str:
    found = re.search(pattern, text, re.MULTILINE | re.DOTALL)
    if not found:
        raise AssertionError(f"Not found in the style sheets: {pattern}")
    return found[1]


def rule(sheet: str, selector: str) -> str:
    """What the rule for exactly this selector says."""
    return find(rf"^{re.escape(selector)} \{{(.*?)^\}}", (CSS / sheet).read_text())


def colour(name: str, theme: str) -> RGB:
    where = (
        rule("site.css", ":root") if name.startswith("--fun-") else rule("base_style.css", f'[data-theme="{theme}"]')
    )
    digits = find(rf"{name}: #([0-9a-f]{{6}});", where)
    red, green, blue = (int(digits[i : i + 2], 16) for i in (0, 2, 4))
    return red, green, blue


def over(top: RGB, below: RGB, strength: float) -> RGB:
    red, green, blue = (a * strength + b * (1 - strength) for a, b in zip(top, below, strict=True))
    return red, green, blue


def contrast(one: RGB, other: RGB) -> float:
    def light(rgb: RGB) -> float:
        parts = (c / 255 for c in rgb)
        red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    low, high = sorted((light(one), light(other)))
    return (high + 0.05) / (low + 0.05)


def page(theme: str) -> RGB:
    return colour("--color-bg", theme)


def behind(theme: str) -> RGB:
    """The worst case: all three glows at full strength, one over the other."""
    strength = float(find(r"--blob-opacity: ([\d.]+);", rule("site.css", f'[data-theme="{theme}"]')))
    result = page(theme)
    for glow in ("one", "two", "three"):
        says = rule("site.css", f".blob--{glow}")
        # The third glow is weaker than the others.
        share = float(find(r"opacity: calc\(var\(--blob-opacity\) \* ([\d.]+)\);", says)) if glow == "three" else 1
        result = over(colour(find(r"background: var\((--[\w-]+)\);", says), theme), result, strength * share)
    return result


def pop_stops(theme: str) -> list[RGB]:
    """Points along --about-pop. Between two of its colours the blend can be paler than either."""
    text = find(r"--about-pop: (.*?);", rule("about.css", f'[data-theme="{theme}"] .about'))
    if re.sub(r"\s", "", STOP.sub("", text)) != "linear-gradient(100deg,,,)":
        raise AssertionError(f"Not three colours that this test can read: {text}")
    places = []
    for number, (mixed, percent, into, plain, at) in enumerate(STOP.findall(text)):
        here = colour(plain, theme) if plain else over(colour(mixed, theme), colour(into, theme), float(percent) / 100)
        places.append((float(at) / 100 if at else number / 2, here))
    stops = []
    for step in range(STEPS + 1):
        place = step / STEPS
        (start, first), (end, last) = places[:2] if place <= places[1][0] else places[1:]
        stops.append(over(last, first, (place - start) / (end - start)))
    return stops


def text_colour(sheet: str, selector: str, theme: str) -> RGB:
    return colour(find(r"^  color: var\((--[\w-]+)\);", rule(sheet, selector)), theme)


class ColourTests(SimpleTestCase):
    def test_coloured_words_can_be_read_on_the_glows(self) -> None:
        for theme in THEMES:
            for number, stop in enumerate(pop_stops(theme)):
                with self.subTest(theme=theme, number=number):
                    self.assertGreaterEqual(contrast(stop, behind(theme)), 3.0)
                    self.assertGreaterEqual(contrast(stop, page(theme)), 3.0)

    def test_small_text_can_be_read_on_the_glows(self) -> None:
        for sheet, selector in (
            ("about.css", ".about-lede"),
            ("about_me.css", ".about-me .section-kicker"),
            ("about_me.css", ".now-updated"),
        ):
            for theme in THEMES:
                with self.subTest(selector=selector, theme=theme):
                    self.assertGreaterEqual(contrast(text_colour(sheet, selector, theme), behind(theme)), 4.5)

    def test_both_kinds_of_coloured_words_use_these_colours(self) -> None:
        # The second colour is for a browser without JavaScript: a script sets the theme, and so --about-pop.
        for selector in (".about-title-pop", ".number-value"):
            with self.subTest(selector=selector):
                self.assertRegex(
                    rule("about.css", selector),
                    r"(?s)background: var\(\s*--about-pop,\s*linear-gradient\(CanvasText, CanvasText\)\s*\);"
                    r".*background-clip: text;",
                )
