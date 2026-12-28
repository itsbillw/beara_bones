"""`make help` is how a newcomer finds the commands, so it must list every one that has a description."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_help_lists_every_described_command():
    described = re.findall(r"^([^\s:#]+):.*?## ", (ROOT / "Makefile").read_text(), flags=re.M)
    shown = subprocess.run(["make", "help"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    listed = re.findall(r"^  \x1b\[36m(\S+)", shown, flags=re.M)
    assert "test-e2e" in described
    assert listed == described
