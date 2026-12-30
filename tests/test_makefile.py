"""`make help` is how a newcomer finds the commands, so it must list every one that has a description."""

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def test_help_lists_every_described_command():
    described = re.findall(r"^([^\s:#]+):.*?## ", (ROOT / "Makefile").read_text(), flags=re.M)
    shown = subprocess.run(["make", "help"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    listed = re.findall(r"^  \x1b\[36m(\S+)", shown, flags=re.M)
    assert "test-e2e" in described
    assert listed == described


def _would_run(*args: str, exported: dict[str, str] | None = None) -> str:
    """The commands that `make <args>` would type, without typing them."""
    typed = ("LEAGUE", "SEASON", "ACCEPT_GAMES", "ACCEPT_RESULTS", "MAKEFLAGS", "MAKELEVEL", "MFLAGS")
    env = {name: value for name, value in os.environ.items() if name not in typed} | (exported or {})
    command = ["make", "-n", "--no-print-directory", *args]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout.strip()


PIPELINE = "cd beara_bones && uv run --no-dev python manage.py run_football_pipeline"


@pytest.mark.parametrize(
    ("typed", "options"),
    [
        ([], "--league 39"),
        (["LEAGUE=140", "SEASON=2025"], "--league 140 --season 2025"),
        (["SEASON=2025"], "--league 39 --season 2025"),
        # Accepting a smaller download never falls back on a league: the command asks for it instead.
        (["ACCEPT_GAMES=171"], "--accept-games 171"),
        (["ACCEPT_RESULTS=80"], "--accept-results 80"),
        (["SEASON=2026", "ACCEPT_GAMES=171"], "--season 2026 --accept-games 171"),
        (
            ["LEAGUE=357", "SEASON=2026", "ACCEPT_GAMES=171", "ACCEPT_RESULTS=0"],
            "--league 357 --season 2026 --accept-games 171 --accept-results 0",
        ),
    ],
)
def test_make_pipeline_passes_on_what_was_typed(typed, options):
    assert _would_run("pipeline", *typed).split() == f"{PIPELINE} {options}".split()


def test_make_pipeline_takes_the_numbers_only_when_typed():
    left = {"ACCEPT_GAMES": "12", "ACCEPT_RESULTS": "0"}  # exported, and forgotten
    assert _would_run("pipeline", exported=left).split() == f"{PIPELINE} --league 39".split()
    assert _would_run("pipeline", "LEAGUE=357", "SEASON=2026", exported=left).split() == (
        f"{PIPELINE} --league 357 --season 2026".split()
    )
    assert _would_run("pipeline", "LEAGUE=357", "SEASON=2026", "ACCEPT_GAMES=144", exported=left).split() == (
        f"{PIPELINE} --league 357 --season 2026 --accept-games 144".split()
    )


def test_make_compare_download_passes_on_the_league_and_season():
    compare = "cd beara_bones && uv run --no-dev python manage.py compare_download"
    assert _would_run("compare-download", "LEAGUE=357", "SEASON=2026").split() == (
        f"{compare} --league 357 --season 2026".split()
    )
    assert _would_run("compare-download").split() == compare.split()
