"""The marts parity check (Project D, D1): today's code against the serving marts, on the same data.

Run by ``manage.py check_marts_parity``, once on the Pi over every league-season, before the site
switches to the marts (D2). For each league-season:

1. **Inputs.** data_fixture and serving.fct_matches must hold the same fixtures (by fixture_id,
   every loaded field). No fixtures on either side is ``empty``; any difference is ``inputs
   differ``, listed and not compared further, so a data gap never looks like a marts bug.
2. **Python facts.** Today's ``data.season.season_payload`` against ``data.serving_payload``'s, on
   every key today's has; the landing-page teaser (``standings``) against the new ``teaser``.
   A teaser difference that is one of the spec's known disagreements (a full tie in another name
   order, or a season with undated played games) is listed in its own group and doesn't count as
   ``differ``; any other teaser difference does.
3. **JavaScript facts.** Both payloads, and the marts' ``season_tables`` (every view at every k),
   go to one JSON file under ``data/football/parity/``;
   ``scripts/parity/compare.js`` computes today's facts from the old payload with the page's own
   code and diffs them against the new payload's precomputed ones.
4. **Payload size.** gzip of the new embedded payload over gzip of today's, within 2× for every
   league-season with at least 100 page fixtures (ruling R9; smaller ones are only reported).

Then Elo per league and head-to-head per pair of API team ids that have met. Floats compare to
1e-9; Elo ratings are the rounded integers the page shows. Head-to-head meetings compare in the
order returned, except that meetings sharing a kick-off compare in any order among themselves
(ruling R8: today's order for those is whatever Postgres returns).

Both sides run uncached: the check swaps a dummy cache into the builders, so it neither reads an
entry from before the data changed nor fills the site's cache with thousands of pairs.
"""

import gzip
import json
import os
import shutil
import subprocess  # nosec B404 - runs node on a script in the repo, no shell
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from django.core.cache.backends.dummy import DummyCache
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q

from football.fixtures_table import COLUMNS
from football.warehouse import REPO_ROOT, duckdb_path

from . import elo, season, serving_payload
from .batch_report import BatchReport
from .fixture_diff import _values
from .loading import fixture_from_row
from .models import Fixture, League, Season
from .serving_models import ServingHeadToHead, ServingMatch

NODE_HINT = (
    "node not found: sudo apt install -y nodejs (remove after with: sudo apt purge -y nodejs && sudo apt autoremove -y)"
)
COMPARE_JS = REPO_ROOT / "scripts" / "parity" / "compare.js"
MAX_PAYLOAD_RATIO = 2.0
# The budget holds for real seasons only (ruling R9): below this many page fixtures, the new fixed parts
# (matchweeks, team stats, game state) outweigh today's whole payload. Smaller ones are reported, not gated.
BUDGET_MIN_FIXTURES = 100
FLOAT_TOLERANCE = 1e-9
PAYLOADS_FILE, DIFFERENCES_FILE = "payloads.json", "differences.json"  # compare.js's input and output
# Differences printed per league-season and fact before the rest are counted in one line.
LINES_PER_FACT = 3
# Difference lines printed in all; every line, uncapped, is in DIFFERENCES_FILE when the check isn't clean.
MAX_PRINTED_LINES = 60
# Node's collation follows the shell's locale (sv_SE sorts Zeta before Öster); the marts collate as en.
# ICU reads the variable itself, so the glibc locale needn't be installed.
NODE_LOCALE = "en_GB.UTF-8"
TEASER_FIELDS = (
    *("team_id", "team", "crest", "played", "won", "drawn", "lost", "goals_for", "goals_against"),
    *("goal_difference", "points", "form"),
)


class NodeFailed(RuntimeError):
    """compare.js exited non-zero; the message carries its exit code and stderr."""


def shown_path(path: Path) -> str:
    """The path as the user would type it from the repo root, or absolute when it is elsewhere."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def node_path() -> str | None:
    return shutil.which("node")


def parity_dir() -> Path:
    """data/football/parity/, next to the warehouse."""
    path = duckdb_path().parent / "parity"
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def uncached() -> Iterator[None]:
    """Run today's and the serving builders without the cache (see the module docstring)."""
    modules = (season, elo, serving_payload)
    saved = [getattr(module, "cache") for module in modules]  # noqa: B009 - each imports django's cache
    dummy = DummyCache("parity", {})
    try:
        for module in modules:
            setattr(module, "cache", dummy)  # noqa: B010
        yield
    finally:
        for module, original in zip(modules, saved, strict=True):
            setattr(module, "cache", original)  # noqa: B010


# --- Comparing JSON ------------------------------------------------------------------


def first_difference(old: Any, new: Any, path: str = "") -> str | None:
    """'path: old vs new' at the first place two JSON values differ (floats to FLOAT_TOLERANCE), else None."""
    where = path or "value"
    if isinstance(old, dict) and isinstance(new, dict):
        for key in old.keys() | new.keys():
            if key not in new:
                return f"{path}.{key}: {_show(old[key])} vs missing".lstrip(".")
            if key not in old:
                return f"{path}.{key}: missing vs {_show(new[key])}".lstrip(".")
        for key in old:
            found = first_difference(old[key], new[key], f"{path}.{key}".lstrip("."))
            if found:
                return found
        if list(old) != list(new):
            return f"{where}: key order {list(old)} vs {list(new)}"
        return None
    if isinstance(old, list) and isinstance(new, list):
        for i, (a, b) in enumerate(zip(old, new, strict=False)):
            found = first_difference(a, b, f"{path}[{i}]")
            if found:
                return found
        if len(old) != len(new):
            return f"{where}: {len(old)} vs {len(new)} items"
        return None
    numbers = (float, int)
    if all(isinstance(v, numbers) and not isinstance(v, bool) for v in (old, new)):
        return None if abs(old - new) <= FLOAT_TOLERANCE else f"{where}: {_show(old)} vs {_show(new)}"
    if old != new or type(old) is not type(new):
        return f"{where}: {_show(old)} vs {_show(new)}"
    return None


def _show(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, cls=DjangoJSONEncoder)
    return text if len(text) <= 80 else text[:77] + "..."


def _json(value: Any) -> Any:
    """As the page receives it: through Django's JSON encoder and back."""
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


def _gzip_size(value: Any) -> int:
    return len(gzip.compress(json.dumps(value, cls=DjangoJSONEncoder, separators=(",", ":")).encode(), mtime=0))


# --- The report ----------------------------------------------------------------------


@dataclass
class ParityReport:
    """Everything the command prints. ``batch`` counts the league-seasons (identical, differ, inputs
    differ, empty); differences are lines, already prefixed with their league-season or league."""

    batch: BatchReport = field(default_factory=BatchReport)
    differences: list[str] = field(default_factory=list)  # to print: at most LINES_PER_FACT per fact
    all_differences: list[str] = field(default_factory=list)  # every line, for DIFFERENCES_FILE
    teaser: list[str] = field(default_factory=list)
    per_league_season: dict[tuple[int, int], str] = field(default_factory=dict)  # for -v 2
    elo: dict[str, int] = field(default_factory=lambda: {"identical": 0, "differ": 0, "skipped": 0})
    h2h: dict[str, int] = field(default_factory=lambda: {"identical": 0, "differ": 0, "skipped": 0})
    largest_ratio: float = 0.0  # over league-seasons with BUDGET_MIN_FIXTURES or more page fixtures
    largest_small_ratio: float = 0.0  # over the smaller ones, which the budget doesn't gate

    @property
    def clean(self) -> bool:
        return (
            self.batch.differ == 0
            and not self.batch.inputs_differ
            and self.elo["differ"] == 0
            and self.h2h["differ"] == 0
            and self.largest_ratio <= MAX_PAYLOAD_RATIO
        )

    def add(self, line: str) -> None:
        """A difference line, printed and kept."""
        self.differences.append(line)
        self.all_differences.append(line)

    def printed_differences(self, differences_file: Path) -> list[str]:
        """At most MAX_PRINTED_LINES difference lines, then one line saying how many more and where."""
        lines = self.differences[:MAX_PRINTED_LINES]
        if len(self.differences) > MAX_PRINTED_LINES:
            more = len(self.differences) - MAX_PRINTED_LINES
            lines.append(f"… {more} more (all in {shown_path(differences_file)})")
        return lines

    def _payload(self) -> str:
        gated = f"seasons ≥{BUDGET_MIN_FIXTURES} games"
        if self.largest_ratio:
            return f"largest {self.largest_ratio:.2f}× today (gzip, {gated})"
        return f"no {gated} (largest {self.largest_small_ratio:.2f}× today, gzip)"

    def summary(self) -> str:
        b = self.batch
        return (
            f"{b.total} league-season(s): {b.ok} identical, {b.differ} differ, {len(b.inputs_differ)} inputs differ, "
            f"{len(b.empty)} empty; Elo: {_counted(self.elo, 'league')}; h2h: {_counted(self.h2h, 'pair')}; "
            f"payload: {self._payload()}"
        )


def _counted(counts: dict[str, int], noun: str) -> str:
    total = sum(counts.values())
    parts = [f"{counts['identical']:,} {noun}{'s' if counts['identical'] != 1 else ''} identical"]
    if counts["differ"]:
        parts.append(f"{counts['differ']:,} differ")
    if counts["skipped"]:
        parts.append(f"{counts['skipped']:,} skipped (inputs differ)")
    return ", ".join(parts) if total else f"0 {noun}s"


def _capped(lines: list[str], prefix: str) -> list[str]:
    """At most LINES_PER_FACT lines per fact (the word after the prefix), then one line counting the rest."""
    by_fact: dict[str, list[str]] = {}
    for line in lines:
        by_fact.setdefault(line.split(" ", 1)[0].rstrip(":"), []).append(line)
    out: list[str] = []
    for fact, found in by_fact.items():
        out.extend(f"{prefix} {line}" for line in found[:LINES_PER_FACT])
        if len(found) > LINES_PER_FACT:
            out.append(f"{prefix} {fact}: {len(found) - LINES_PER_FACT} more difference(s)")
    return out


# --- The check -----------------------------------------------------------------------


def league_seasons() -> list[tuple[int, int]]:
    """Admin's League × Season grid, plus any league-season either side has fixtures for."""
    grid = {(league, year) for league in League.objects.values_list("id", flat=True) for year in _years()}
    old = set(Fixture.objects.values_list("league_id", "league_season").distinct())
    new = set(ServingMatch.objects.values_list("league", "season").distinct())
    return sorted(grid | old | new)


def _years() -> list[int]:
    return list(Season.objects.values_list("api_year", flat=True))


def compare_inputs(league: int, year: int) -> str | None:
    """None when data_fixture and serving.fct_matches hold the same fixtures, else a short description."""
    db = {f.fixture_id: _values(f) for f in Fixture.objects.filter(league_id=league, league_season=year)}
    rows = ServingMatch.objects.filter(league=league, season=year).values(*COLUMNS)
    marts = {f.fixture_id: _values(f) for f in (fixture_from_row(row, league, year) for row in rows)}
    if db == marts:
        return None
    added, removed = len(marts.keys() - db.keys()), len(db.keys() - marts.keys())
    changed = sorted(k for k in db.keys() & marts.keys() if db[k] != marts[k])
    first = f", first changed fixture {changed[0]}" if changed else ""
    return (
        f"data_fixture={len(db)} marts={len(marts)} only in marts={added} only in data_fixture={removed} "
        f"changed={len(changed)}{first}"
    )


def _tie(row: dict[str, Any]) -> tuple[int, int, int]:
    return row["points"], row["goal_difference"], row["goals_for"]


def _teaser_lines(old_payload: dict[str, Any], league: int, year: int) -> tuple[list[str], list[str]]:
    """(expected, unexpected) teaser difference lines.

    A difference is expected (the spec's known disagreements) only when (a) the same rows are merely
    in another order and every row that moved ties with the row now in its place on points, goal
    difference and goals (a full tie: binary vs locale name order), or (b) the season has played games
    with no kick-off date, which today's teaser counts and the page doesn't. Anything else is a bug.
    """
    old = [{f: getattr(row, f) for f in TEASER_FIELDS} for row in season.standings(old_payload)]
    new = [{f: row[f] for f in TEASER_FIELDS} for row in serving_payload.teaser(league, year, len(old))]
    found = first_difference(old, new)
    if not found:
        return [], []
    order = " ".join(r["team"] for r in old)
    new_order = " ".join(r["team"] for r in new)
    detail = f"order {order} vs {new_order}" if order != new_order else found
    line = f"league={league} season={year} teaser {detail}"

    def canonical(rows: list[dict[str, Any]]) -> list[str]:
        return sorted(json.dumps(r, sort_keys=True) for r in rows)

    reordered_ties = canonical(old) == canonical(new) and all(
        _tie(a) == _tie(b) for a, b in zip(old, new, strict=True) if a != b
    )
    undated = any(m["state"] == "played" and m["date"] is None for m in old_payload["matches"])
    return ([line], []) if reordered_ties or undated else ([], [line])


def run_parity(work_dir: Path, *, node: str) -> ParityReport:
    """The whole check; the caller prints the report. ``node`` is the node executable."""
    report = ParityReport()
    with uncached():
        _check_league_seasons(report, work_dir, node)
        _check_elo(report)
        _check_h2h(report)
    if report.clean:  # keep the exchange files only when there is something to look into
        for name in (PAYLOADS_FILE, DIFFERENCES_FILE):
            (work_dir / name).unlink(missing_ok=True)
    else:  # every difference line, Python's and node's, uncapped
        content = {"differences": report.all_differences, "teaser": report.teaser}
        (work_dir / DIFFERENCES_FILE).write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n")
    return report


def _check_league_seasons(report: ParityReport, work_dir: Path, node: str) -> None:
    to_compare: list[dict[str, Any]] = []
    python_lines: dict[tuple[int, int], list[str]] = {}
    for league, year in league_seasons():
        inputs = compare_inputs(league, year)
        if inputs is not None:
            report.batch.count(league, year, "inputs differ")
            report.add(f"league={league} season={year} inputs differ: {inputs}")
            report.per_league_season[(league, year)] = f"league={league} season={year}: inputs differ"
            continue
        if not Fixture.objects.filter(league_id=league, league_season=year).exists():
            report.batch.count(league, year, "empty")
            report.per_league_season[(league, year)] = f"league={league} season={year}: empty"
            continue
        today = season.season_payload(league, year)
        old = _json(today)
        new = _json(serving_payload.season_payload(league, year))
        tables = _json(serving_payload.season_tables(league, year))
        lines = []
        for key in old:
            if key == "matches":
                found = first_difference(old[key], [{k: v for k, v in m.items() if k != "k"} for m in new[key]], key)
            else:
                found = first_difference(old[key], new[key], key)
            if found:
                lines.append(f"payload {found}")
        python_lines[(league, year)] = lines
        expected, unexpected = _teaser_lines(today, league, year)
        report.teaser.extend(expected)
        lines.extend(line.split(" ", 2)[2] for line in unexpected)  # counted as a difference
        ratio = _gzip_size(new) / _gzip_size(old)
        gated = len(new["matches"]) >= BUDGET_MIN_FIXTURES
        if gated:
            report.largest_ratio = max(report.largest_ratio, ratio)
            if ratio > MAX_PAYLOAD_RATIO:
                report.add(
                    f"league={league} season={year} payload size: {ratio:.2f}× today (gzip), over {MAX_PAYLOAD_RATIO}×"
                )
        else:
            report.largest_small_ratio = max(report.largest_small_ratio, ratio)
        to_compare.append(
            {"league": league, "season": year, "old": old, "new": new, "tables": tables, "ratio": ratio, "gated": gated}
        )

    js_lines = _run_node(to_compare, work_dir, node)
    for item in to_compare:
        key = (item["league"], item["season"])
        prefix = f"league={key[0]} season={key[1]}"
        every = python_lines[key] + js_lines.get(key, [])
        lines = _capped(every, prefix)
        report.differences.extend(lines)
        report.all_differences.extend(f"{prefix} {line}" for line in every)
        outcome = "differ" if lines else "identical"
        report.batch.count(*key, outcome)
        detail = f", {len(every)} difference(s)" if lines else ""
        note = "" if item["gated"] else f", under {BUDGET_MIN_FIXTURES} games so not gated"
        report.per_league_season[key] = f"{prefix}: {outcome}{detail}, payload {item['ratio']:.2f}× today (gzip{note})"


def _run_node(items: list[dict[str, Any]], work_dir: Path, node: str) -> dict[tuple[int, int], list[str]]:
    """Run compare.js over the payloads; {(league, season): difference lines}."""
    if not items:
        return {}
    source, target = work_dir / PAYLOADS_FILE, work_dir / DIFFERENCES_FILE
    source.write_text(json.dumps({"league_seasons": items}, cls=DjangoJSONEncoder))
    target.unlink(missing_ok=True)
    inherited = {k: v for k, v in os.environ.items() if not k.startswith("LC_")}
    env = {**inherited, "TZ": "Europe/London", "LC_ALL": NODE_LOCALE, "LANG": NODE_LOCALE}
    done = subprocess.run(  # nosec B603
        [node, str(COMPARE_JS), str(source), str(target)], env=env, stderr=subprocess.PIPE, text=True, check=False
    )
    if done.returncode != 0:
        raise NodeFailed(f"node failed (exit {done.returncode}): {done.stderr.strip()}")
    results = json.loads(target.read_text())["results"]
    return {(r["league"], r["season"]): r["differences"] for r in results}


def _check_elo(report: ParityReport) -> None:
    skipped_leagues = {league for league, _ in report.batch.inputs_differ}
    leagues = sorted({league for league, _ in league_seasons()})
    for league in leagues:
        if league in skipped_leagues:
            report.elo["skipped"] += 1
            continue
        old, new = _json(elo.elo_history(league)), _json(serving_payload.elo_history(league))
        found = first_difference(old, new)  # dict key order counts: it is the order of the teams
        if found:
            report.elo["differ"] += 1
            report.add(f"league={league} elo {found}")
        else:
            report.elo["identical"] += 1


def _h2h_pairs() -> set[tuple[int, int]]:
    """Every pair of API team ids with a played meeting, on either side, lower id first."""
    pairs = set()
    for home, away, status, hg, ag in Fixture.objects.filter(
        home_team_id__isnull=False, away_team_id__isnull=False
    ).values_list("home_team_id", "away_team_id", "status_short", "goals_home", "goals_away"):
        if home != away and season.match_state(status, hg, ag) == "played":
            pairs.add((min(home, away), max(home, away)))
    pairs |= set(ServingHeadToHead.objects.values_list("team_a", "team_b"))
    return pairs


def _by_kickoff(record: dict[str, Any]) -> dict[str, Any]:
    """The record with each run of meetings on the same kick-off in one fixed order (ruling R8).

    Only order within a run is relaxed (today's order there is whatever Postgres returns); the order
    across kick-offs, newest first, is what the page lists and is compared as returned.
    """
    meetings: list[dict[str, Any]] = []
    run: list[dict[str, Any]] = []
    for meeting in [*record["meetings"], None]:
        if run and (meeting is None or meeting["date"] != run[0]["date"]):
            meetings.extend(sorted(run, key=lambda m: json.dumps(m, sort_keys=True)))
            run = []
        if meeting is not None:
            run.append(meeting)
    return {**record, "meetings": meetings}


def _check_h2h(report: ParityReport) -> None:
    skipped_teams: set[int] = set()
    for league, year in report.batch.inputs_differ:
        either = Q(league_id=league, league_season=year)
        for home, away in Fixture.objects.filter(either).values_list("home_team_id", "away_team_id"):
            skipped_teams.update((home, away))
        for home, away in ServingMatch.objects.filter(league=league, season=year).values_list(
            "home_team_id", "away_team_id"
        ):
            skipped_teams.update((home, away))
    for a, b in sorted(_h2h_pairs()):
        if a in skipped_teams or b in skipped_teams:
            report.h2h["skipped"] += 1
            continue
        old = _by_kickoff(_json(season.head_to_head(a, b)))
        new = _by_kickoff(_json(serving_payload.head_to_head(a, b)))
        found = first_difference(old, new)
        if found:
            report.h2h["differ"] += 1
            report.add(f"h2h {a} v {b}: {found}")
        else:
            report.h2h["identical"] += 1
