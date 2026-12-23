"""Draw the README's moving season race from the site's own chart of the demo league.

    make run-dev                                # in another terminal, with the demo league loaded
    uv run python scripts/build_readme_race.py  # writes docs/images/season-race.svg

The lines, colours and names are read off the football page in its Position view. The motion is
CSS inside the SVG, so the picture is small, stays sharp, plays three times and then rests on the
final table. Visitors who ask for less motion see the final table straight away.

The demo league keeps real clubs' crests out of the repo. Re-run after changing the race chart.
Needs a browser: ``uv run playwright install chromium``.
"""

import re
import sys
from html import escape
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "images" / "season-race.svg"
PAGE = "/data?league=990000&season=2025"  # the demo league's finished season

RACE_SECONDS = 15
REST_SECONDS = 3
PLAYS = 3
HEAD = 74  # height of the title above the chart
MARGIN = 24  # room on the right for the longest name
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"

READ_CHART = """() => {
  const chart = document.querySelector('#fd-race-chart svg');
  const number = (node, name) => Number(node.getAttribute(name));
  return {
    width: number(chart, 'width'),
    height: number(chart, 'height'),
    bands: [...chart.querySelectorAll('.fd-band')].map((band) => ({
      kind: band.classList[1].replace('fd-band--', ''), x: number(band, 'x'), y: number(band, 'y'),
      width: number(band, 'width'), height: number(band, 'height'), fill: getComputedStyle(band).fill,
      opacity: getComputedStyle(band).opacity,
    })),
    axis: [...chart.querySelectorAll('.fd-race-grid text')].map((label) => ({
      x: number(label, 'x'), y: number(label, 'y'), anchor: label.getAttribute('text-anchor'), text: label.textContent,
    })),
    teams: [...chart.querySelectorAll('.fd-race-line')].map((line) => ({
      colour: line.getAttribute('stroke'), path: line.getAttribute('d'),
      name: chart.querySelector(`.fd-race-end[data-team="${line.dataset.team}"] text`).textContent,
    })),
  };
}"""


def read_chart(site: str) -> dict[str, Any]:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1000, "height": 900},
            color_scheme="dark",
            reduced_motion="reduce",
        )
        page.goto(site + PAGE, wait_until="networkidle")
        page.click("[data-race-mode=position]")
        chart: dict[str, Any] = page.evaluate(READ_CHART)
        browser.close()
    if not chart["teams"]:
        raise SystemExit("The race is empty. Load the demo league first: manage.py seed_demo_football")
    return chart


def stops(path: str) -> list[tuple[float, float]]:
    """Where a line is after each matchweek: the start of its path, then the end of each curve."""
    start, *curves = re.split(r"[MC]", path)[1:]
    points = [start, *(curve.split(" ")[-1] for curve in curves)]
    return [(float(x), float(y)) for x, y in (point.split(",") for point in points)]


def keyframes(name: str, points: list[tuple[float, float]]) -> str:
    """One team's climbs and falls, measured from where it finishes. Weeks that change nothing are left out."""
    share = 100 * RACE_SECONDS / (RACE_SECONDS + REST_SECONDS) / (len(points) - 1)
    ys = [y for _, y in points]
    frames = [
        f"{week * share:.2f}%{{transform:translateY({y - ys[-1]:.1f}px)}}"
        for week, y in enumerate(ys)
        if week in (0, len(ys) - 1) or not ys[week - 1] == y == ys[week + 1]
    ]
    return f"@keyframes {name}{{{''.join(frames)}to{{transform:none}}}}"


def draw(chart: dict[str, Any]) -> str:
    width, height = chart["width"] + MARGIN, chart["height"] + HEAD
    teams = [(team, stops(team["path"])) for team in chart["teams"]]
    first_x, last_x = teams[0][1][0][0], teams[0][1][-1][0]
    weeks = len(teams[0][1])
    raced = 100 * RACE_SECONDS / (RACE_SECONDS + REST_SECONDS)
    # The markers follow the same curve as the lines: each week's bend is this exact easing.
    css = [
        f"text{{font-family:{FONT};fill:#e8eeef}}",
        ".axis{font-size:11px;fill:#9fb0b2}.name{font-size:12px;font-weight:600}",
        f".run,.week,.team{{animation:run {RACE_SECONDS + REST_SECONDS}s linear {PLAYS}}}",
        ".team{animation-timing-function:cubic-bezier(.5,0,.5,1)}",
        f".week{{animation-name:week;animation-timing-function:steps({weeks - 1})}}",
        "@media (prefers-reduced-motion:reduce){.run,.week,.team{animation:none}}",
        f"@keyframes run{{from{{transform:translateX({first_x - last_x:.1f}px)}}{raced:.2f}%,to{{transform:none}}}}",
        f"@keyframes week{{from{{transform:translateY({(weeks - 1) * 30}px)}}{raced:.2f}%,to{{transform:none}}}}",
    ]
    css += [keyframes(f"t{n}", points) for n, (_, points) in enumerate(teams)]
    css += [f"#t{n}{{animation-name:t{n}}}" for n in range(len(teams))]

    bands = "".join(
        f'<rect x="{b["x"]:.0f}" y="{b["y"]:.1f}" width="{b["width"]:.0f}" height="{b["height"]:.1f}"'
        f' fill="{b["fill"]}" opacity="{b["opacity"]}"/>'
        for b in chart["bands"]
    )
    axis = "".join(
        f'<text class="axis" x="{a["x"]:.1f}" y="{a["y"]:.1f}" text-anchor="{a["anchor"]}">{escape(a["text"])}</text>'
        for a in chart["axis"]
    )
    lines = "".join(f'<path d="{team["path"]}" stroke="{team["colour"]}"/>' for team, _ in teams)
    ends = "".join(
        f'<g transform="translate({last_x:.1f} {points[-1][1]:.1f})"><g class="team" id="t{n}">'
        f'<circle r="7" fill="{team["colour"]}"/><text class="name" x="14" y="4">{escape(team["name"])}</text></g></g>'
        for n, (team, points) in enumerate(teams)
    )
    counter = "".join(
        f'<text x="160" y="{22 - (weeks - week) * 30}" text-anchor="end" font-size="18" font-weight="700">'
        f"Matchweek {week}</text>"
        for week in range(1, weeks + 1)
    )
    # The cover hides each line until the race reaches it; it ends up outside the picture's edge.
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"'
        f' width="{width}" height="{height}" role="img">'
        "<title>The season race: twenty made-up teams changing places in the league, matchweek by matchweek</title>"
        f"<style>{''.join(css)}</style>"
        f'<rect width="{width}" height="{height}" rx="16" fill="#192224"/>'
        '<text x="24" y="38" font-size="20" font-weight="700">The season race</text>'
        '<text class="axis" x="24" y="58" style="font-size:13px">'
        "League position after every matchweek, demo league</text>"
        f'<svg x="{width - 184}" y="20" width="160" height="30"><g class="week">{counter}</g></svg>'
        f'<g transform="translate(0 {HEAD})">{bands}'
        f'<g fill="none" stroke-width="2.25" stroke-linejoin="round">{lines}</g>'
        f'<rect class="run" x="{last_x:.1f}" width="{width}" height="{chart["height"] - 26}" fill="#192224"/>'
        f'{axis}<g class="run">{ends}</g></g></svg>\n'
    )


def main() -> None:
    site = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    OUT.write_text(draw(read_chart(site)), encoding="utf-8")
    print(f"Wrote {OUT.name} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
