"""Tests of the data app: serving payload."""

import json
import os
from typing import Any

from django.db.models import F
from django.test import TestCase
from django.urls import reverse

from data.models import Fixture, League, Season
from football.testing import FIXED_LISTS

from .helpers import MARTS_FIXTURES, _earlier_season, _marts_page, _publish

GOLDEN = MARTS_FIXTURES / "golden"


UPDATE_GOLDEN_ENV = "UPDATE_MARTS_GOLDEN"


def _golden(name: str) -> Any:
    return json.loads((GOLDEN / name).read_text())


def _marts_pages() -> dict[tuple[int, int], dict | list[dict]]:
    """Every hand-made league-season, plus an earlier season of league 998 (so Elo carries over the summer:
    one team leaves, several come up)."""
    pages: dict[tuple[int, int], dict | list[dict]] = {}
    for path in sorted(MARTS_FIXTURES.glob("*.json")):
        page = json.loads(path.read_text())
        pages[(int(page["parameters"]["league"]), int(page["parameters"]["season"]))] = page
    pages[(998, 2024)] = _earlier_season(_marts_page("league39_six_teams"), 998, 2024, id_offset=2000, rename={6: 60})
    return pages


class ServingPayloadTests(TestCase):
    """data.serving_payload over published marts: today's JSON (golden files), plus the precomputed facts.

    One warehouse, published once into the test database's serving schema.
    """

    LEAGUE_SEASONS = sorted(_marts_pages())

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, _marts_pages(), run_id="serving-payload-tests", lists=FIXED_LISTS)
        Season.objects.get_or_create(api_year=2024, defaults={"display": "2024/25"})
        League.objects.get_or_create(id=357, defaults={"name": "Empty League", "order": 9})
        Season.objects.get_or_create(api_year=2010, defaults={"display": "2010/11"})

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_season_payload_has_todays_keys_plus_the_facts(self) -> None:
        from data import serving_payload

        cases = [*self.LEAGUE_SEASONS, (39, 1999), (None, None)]
        self.assertIn((357, 2010), cases)  # an empty league-season
        self.assertIn((994, 2025), cases)  # a cup: no regular season
        self.assertIn((992, 2025), cases)  # accented names in a full tie
        today = {"league", "season", "teams", "matches", "zones", "total_rounds", "h2h_url", "elo_url"}
        facts = {"snapshots", "table", "series", "team_stats", "records", "game_state"}
        for league, year in cases:
            with self.subTest(league=league, season=year):
                payload = serving_payload.season_payload(league, year)
                self.assertEqual(set(payload), today | facts | {"fixtures", "table_facts"})
                for m in payload["matches"]:
                    self.assertEqual(
                        set(m),
                        {
                            "id",
                            "date",
                            "round",
                            "home",
                            "away",
                            "hg",
                            "ag",
                            "hth",
                            "hta",
                            "state",
                            "status",
                            "venue",
                            "k",
                        },
                    )
                json.dumps(payload)  # JSON-safe for json_script

    def test_empty_league_season_has_empty_facts(self) -> None:
        from data.serving_payload import season_payload, season_tables, teaser

        for league, year in ((357, 2010), (None, None)):
            payload = season_payload(league, year)
            self.assertEqual([payload[k] for k in ("snapshots", "table", "series", "team_stats", "records")], [[]] * 5)
            self.assertEqual(payload["game_state"], {"teams": [], "league": None})
            self.assertEqual(season_tables(league, year), {"overall": [], "home": [], "away": [], "form": [], "ht": []})
            self.assertEqual(teaser(league, year, 5), [])

    def test_each_match_has_the_matchweek_that_first_counts_it(self) -> None:
        from datetime import datetime

        from data.serving_payload import season_payload

        for league, year in self.LEAGUE_SEASONS:
            payload = season_payload(league, year)
            cutoffs = [datetime.fromisoformat(s[3]) for s in payload["snapshots"]]
            for m in payload["matches"]:
                with self.subTest(league=league, match=m["id"]):
                    if m["state"] != "played" or m["date"] is None:
                        self.assertIsNone(m["k"])
                        continue
                    when = datetime.fromisoformat(m["date"])
                    self.assertGreaterEqual(m["k"], 1)
                    self.assertLessEqual(when, cutoffs[m["k"]])
                    self.assertGreater(when, cutoffs[m["k"] - 1])

    def test_snapshots(self) -> None:
        from data.serving_payload import season_payload

        snapshots = season_payload(39, 2025)["snapshots"]
        self.assertEqual(snapshots[0], ["Start", None, 0, "1970-01-01T00:00:00.000+00:00", 0])
        self.assertEqual(snapshots[1], ["Matchweek 1", "MW1", 1, "2025-08-17T22:59:59.999+00:00", 2])
        self.assertEqual(snapshots[-1][4], 15)  # every game counted by the last matchweek
        cup = season_payload(994, 2025)["snapshots"]
        self.assertEqual([s[:3] for s in cup], [["Start", None, 0], ["Week 1", "W1", 1]])

    def test_overall_table_at_the_last_matchweek_agrees_with_a_tally_of_the_matches(self) -> None:
        from data.serving_payload import season_payload, season_tables

        for league, year in self.LEAGUE_SEASONS:
            payload = season_payload(league, year)
            if not payload["matches"]:
                continue
            with self.subTest(league=league, season=year):
                tables = season_tables(league, year)["overall"]
                self.assertEqual(len(tables), len(payload["snapshots"]))
                self.assertTrue(all(len(rows) == len(payload["teams"]) for rows in tables))
                self.assertEqual(payload["table"], tables[-1])
                # The race series is the overall table at every k, by team.
                for team, pos, pts, gd in payload["series"]:
                    self.assertEqual(pos[0], None)
                    for k, rows in enumerate(tables):
                        at = [row[0] for row in rows].index(team)
                        row = rows[at]
                        self.assertEqual((pos[k] if k else at + 1, pts[k], gd[k]), (at + 1, row[7], row[5] - row[6]))
                self.assertEqual([s[0] for s in payload["series"]], [t["id"] for t in payload["teams"]])
                expected: dict[int, list[int]] = {t["id"]: [0] * 7 for t in payload["teams"]}
                for m in payload["matches"]:
                    if m["state"] != "played":
                        continue
                    for team, scored, conceded in ((m["home"], m["hg"], m["ag"]), (m["away"], m["ag"], m["hg"])):
                        row = expected[team]
                        row[0] += 1
                        row[1 if scored > conceded else 2 if scored == conceded else 3] += 1
                        row[4] += scored
                        row[5] += conceded
                        row[6] += 3 if scored > conceded else 1 if scored == conceded else 0
                last = tables[-1]
                self.assertEqual({row[0]: row[1:8] for row in last}, expected)
                ranked = [(-row[7], -(row[5] - row[6]), -row[5]) for row in last]
                self.assertEqual(ranked, sorted(ranked))
                for row in last:
                    form = [payload["matches"][i] for i in row[8]]
                    self.assertLessEqual(len(form), 5)
                    self.assertTrue(all(row[0] in (m["home"], m["away"]) for m in form))
                    self.assertEqual(row[8], sorted(row[8]))  # oldest first: matches are in date, fixture_id order

    def test_accented_names_tied_sort_in_locale_order_in_every_view(self) -> None:
        """Review Focus 1: Málaga and Mallorca, both 1-0 winners at matchweek 1, then 1-1 with each other."""
        from data.serving_payload import season_payload, season_tables

        payload = season_payload(992, 2025)
        names = {t["id"]: t["name"] for t in payload["teams"]}
        tables = season_tables(992, 2025)
        tied = []
        for view, by_k in tables.items():
            for k in (1, 2):
                rows = {names[row[0]]: row for row in by_k[k]}
                totals = [(row[7], row[5] - row[6], row[5]) for row in (rows["Málaga"], rows["Mallorca"])]
                if totals[0] != totals[1]:  # points, goal difference, goals
                    continue
                tied.append((view, k))
                order = [names[row[0]] for row in by_k[k]]
                self.assertLess(order.index("Málaga"), order.index("Mallorca"), (view, k))
        self.assertEqual(
            tied,
            [("overall", 1), ("overall", 2), ("home", 1), ("away", 1), ("form", 1), ("form", 2), ("ht", 1), ("ht", 2)],
        )
        self.assertEqual([names[row[0]] for row in tables["overall"][1][:2]], ["Málaga", "Mallorca"])
        self.assertEqual([names[row[0]] for row in payload["table"][:2]], ["Málaga", "Mallorca"])

    def test_team_stats_agree_with_the_matches(self) -> None:
        from data.serving_payload import TEAM_STATS_COLUMNS, season_payload

        payload = season_payload(998, 2025)
        self.assertEqual([s[0] for s in payload["team_stats"]], [t["id"] for t in payload["teams"]])
        for stats in payload["team_stats"]:
            row = dict(zip(TEAM_STATS_COLUMNS, stats, strict=True))
            games = [m for m in payload["matches"] if m["state"] == "played" and row["team"] in (m["home"], m["away"])]
            scores = [(m["hg"], m["ag"]) if m["home"] == row["team"] else (m["ag"], m["hg"]) for m in games]
            points = [3 if f > a else 1 if f == a else 0 for f, a in scores]
            with self.subTest(team=row["team"]):
                self.assertEqual(row["played"], len(games))
                self.assertAlmostEqual(row["ppg"], sum(points) / len(points))
                self.assertAlmostEqual(row["form_ppg"], sum(points[-6:]) / len(points[-6:]))
                self.assertEqual((row["gf"], row["ga"]), (sum(f for f, _ in scores), sum(a for _, a in scores)))
                self.assertEqual(row["clean_sheets"], sum(1 for _, a in scores if a == 0))
                self.assertEqual(row["last_result"], "WDL"[[3, 1, 0].index(points[-1])])
                self.assertIn(row["streak_kind"], {"won_run", "unbeaten", "lost_run", "winless", "last_result"})

    def test_records_point_at_matches_and_teams(self) -> None:
        from data.serving_payload import season_payload

        payload = season_payload(39, 2025)
        records = payload["records"]
        self.assertEqual(
            [r[0] for r in records],
            [
                "biggest_win",
                "goal_fest",
                "longest_winning_run",
                "longest_unbeaten_run",
                "form_team",
                "most_goals",
                "meanest_defence",
                "most_clean_sheets",
                "fortress",
                "best_travellers",
            ],
        )
        biggest = payload["matches"][records[0][1]]
        self.assertEqual(abs(biggest["hg"] - biggest["ag"]), records[0][3])
        self.assertIsNone(records[0][2])
        teams = {t["id"] for t in payload["teams"]}
        for record in records[2:]:
            self.assertIsNone(record[1])
            self.assertIn(record[2], teams)

    def test_game_state_has_a_row_per_team_and_a_league_row(self) -> None:
        from data.serving_payload import GAME_STATE_LEAGUE_COLUMNS, GAME_STATE_TEAM_COLUMNS, season_payload

        payload = season_payload(39, 2025)
        state = payload["game_state"]
        self.assertEqual([r[0] for r in state["teams"]], [t["id"] for t in payload["teams"]])
        self.assertTrue(all(len(r) == len(GAME_STATE_TEAM_COLUMNS) for r in state["teams"]))
        league = dict(zip(GAME_STATE_LEAGUE_COLUMNS, state["league"], strict=True))
        with_ht = [m for m in payload["matches"] if m["hth"] is not None]
        self.assertEqual(league["games"], len(with_ht))
        self.assertEqual(league["first_half_goals"], sum(m["hth"] + m["hta"] for m in with_ht))

    def test_season_tables_give_every_view_in_the_same_layout(self) -> None:
        from data.serving_payload import season_payload, season_tables

        payload = season_payload(39, 2025)
        views = season_tables(39, 2025)
        self.assertEqual(list(views), ["overall", "home", "away", "form", "ht"])
        played = [m for m in payload["matches"] if m["state"] == "played"]
        for view, rows_by_k in views.items():
            with self.subTest(view=view):
                self.assertEqual(len(rows_by_k), len(payload["snapshots"]))
                self.assertTrue(all(len(rows) == len(payload["teams"]) for rows in rows_by_k))
        home = {row[0]: row[1] for row in views["home"][-1]}
        self.assertEqual(home, {t["id"]: sum(1 for m in played if m["home"] == t["id"]) for t in payload["teams"]})
        self.assertTrue(all(row[1] <= 6 for row in views["form"][-1]))

    def test_head_to_head_is_cached_and_flipped(self) -> None:
        from data.serving_payload import head_to_head

        first = head_to_head(1, 2)
        with self.assertNumQueries(0):
            flipped = head_to_head(2, 1)
        self.assertEqual((flipped["a_wins"], flipped["b_wins"]), (first["b_wins"], first["a_wins"]))

    def test_teaser_is_the_top_of_the_overall_table(self) -> None:
        from data import serving_payload

        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                payload = serving_payload.season_payload(league, year)
                teams = {t["id"]: t for t in payload["teams"]}
                rows = serving_payload.teaser(league, year, 4)
                self.assertEqual([r["team_id"] for r in rows], [row[0] for row in payload["table"][:4]])
                for r, (team, p, w, d, l, gf, ga, pts, form) in zip(rows, payload["table"], strict=False):  # noqa: E741
                    self.assertEqual(
                        (r["team"], r["crest"], r["played"], r["won"], r["drawn"], r["lost"]),
                        (teams[team]["name"], teams[team]["crest"], p, w, d, l),
                    )
                    self.assertEqual((r["goals_for"], r["goals_against"], r["points"]), (gf, ga, pts))
                    self.assertEqual(r["goal_difference"], gf - ga)
                    self.assertEqual(len(r["form"]), len(form))
        # Review Focus 1: in a full tie the teaser now sorts names as the page does.
        self.assertEqual([r["team"] for r in serving_payload.teaser(992, 2025, 2)], ["Málaga", "Mallorca"])

    def test_payloads_are_cached(self) -> None:
        from data import serving_payload

        new = serving_payload.season_payload(39, 2025)
        serving_payload.season_tables(39, 2025)
        with self.assertNumQueries(0):
            self.assertEqual(serving_payload.season_payload(39, 2025), new)
            serving_payload.season_tables(39, 2025)

    def _calendar_league(self) -> int:
        """League 39, switched to a calendar-year league for this test (rolled back after it)."""
        League.objects.update_or_create(id=39, defaults={"name": "League 39", "calendar": League.Calendar.CALENDAR})
        return 39

    def test_season_label_follows_the_league_calendar(self) -> None:
        from data import serving_payload

        league = self._calendar_league()
        year = next(y for lg, y in self.LEAGUE_SEASONS if lg == league)
        self.assertEqual(serving_payload.season_payload(league, year)["season"]["label"], str(year))

    def test_season_label_of_a_league_not_in_admin_is_august_may(self) -> None:
        from data import serving_payload

        self.assertEqual(serving_payload.season_payload(4242, 2025)["season"]["label"], "2025/26")

    def test_head_to_head_meetings_are_labelled_by_their_league(self) -> None:
        from django.db.models import Q

        from data import serving_payload

        league = self._calendar_league()
        a, b = sorted(
            Fixture.objects.filter(league=league).values_list("home_team_id", "away_team_id").first() or (0, 0)
        )
        pair = Q(home_team_id=a, away_team_id=b) | Q(home_team_id=b, away_team_id=a)
        in_league = Fixture.objects.filter(pair, league=league, state="played").count()
        meetings = serving_payload.head_to_head(a, b)["meetings"]
        plain = [m for m in meetings if "/" not in m["season"]]
        self.assertGreater(in_league, 0)
        self.assertLess(in_league, len(meetings))  # the same teams also meet in August–May leagues
        self.assertEqual(len(plain), in_league)  # only league 39's meetings read "2025"

    def test_elo_seasons_are_labelled_by_the_league_calendar(self) -> None:
        from data import serving_payload

        league = self._calendar_league()
        seasons = serving_payload.elo_history(league)["seasons"]
        self.assertTrue(seasons)
        self.assertEqual([s["label"] for s in seasons], [str(s["year"]) for s in seasons])

    def test_golden_files(self) -> None:
        """Every fixture league-season's JSON equals the golden files D1 recorded from today's builders (proven
        equal by the parity check before they were deleted). Rewrite with UPDATE_MARTS_GOLDEN=1 only after a
        deliberate change."""
        from data import serving_payload

        produced: dict[str, Any] = {}
        for league, year in self.LEAGUE_SEASONS:
            produced[f"season_{league}_{year}.json"] = {
                "season_payload": serving_payload.season_payload(league, year),
                "season_tables": serving_payload.season_tables(league, year),
            }
        for league in sorted({league for league, _ in self.LEAGUE_SEASONS}):
            produced[f"elo_{league}.json"] = serving_payload.elo_history(league)
        ids = sorted(set(Fixture.objects.values_list("home_team_id", flat=True)) - {None})
        produced["h2h.json"] = {f"{a}-{b}": serving_payload.head_to_head(a, b) for a in ids for b in ids if a < b}
        produced = json.loads(json.dumps(produced))
        if os.environ.get(UPDATE_GOLDEN_ENV):
            GOLDEN.mkdir(exist_ok=True)
            for name, value in produced.items():
                # Compact, one file per fact: large, machine-written, and kept out of prettier.
                (GOLDEN / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.assertEqual(sorted(p.name for p in GOLDEN.glob("*.json")), sorted(produced))
        for name, value in produced.items():
            with self.subTest(name=name):
                self.assertEqual(value, _golden(name))

    # --- What the site serves -----------------------------------------------------------

    def _embedded(self, league: int, year: int) -> dict:
        """The season payload the page embeds (json_script #fd-season-data)."""
        import re
        from html import unescape

        response = self.client.get(reverse("data:data"), {"league": league, "season": year})
        self.assertEqual(response.status_code, 200)
        found = re.search(
            r'<script id="fd-season-data" type="application/json">(.*?)</script>', response.content.decode(), re.S
        )
        assert found is not None
        embedded: dict = json.loads(unescape(found.group(1)))
        return embedded

    def test_the_pages_embedded_payload_equals_the_golden_files(self) -> None:
        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                golden = _golden(f"season_{league}_{year}.json")
                self.assertEqual(self._embedded(league, year), golden["season_payload"])
                response = self.client.get(reverse("data:season_api"), {"league": league, "season": year})
                self.assertEqual(response.json(), golden["season_payload"])

    # The payload budget (spec Global Constraint: under 2x the pre-marts payload, gzipped; ADR-0013
    # gates seasons of 100+ games). D1's parity check measured synthetic_380 (league 980, 2024) with the
    # old builder, data.season.season_payload, as 5,588 bytes gzipped (task-10 report), the ADR-0013 layout as
    # 1.80x. The embedded payload is 10,215 bytes today (1.83x), the fixtures card's and the league table's
    # facts included, pinned below (2% slack for zlib versions).
    OLD_PAYLOAD_GZIP_980_2024 = 5_588
    PAYLOAD_GZIP_980_2024 = 10_215
    MAX_PAYLOAD_RATIO = 2.0

    def test_the_embedded_payload_stays_within_the_budget(self) -> None:
        """After a deliberate payload change (UPDATE_MARTS_GOLDEN=1), re-measure and update the pin, and the
        ratio must still hold: the golden files alone would let the payload grow unseen."""
        import gzip

        embedded = self._embedded(980, 2024)
        self.assertGreaterEqual(len(embedded["matches"]), 100)
        size = len(gzip.compress(json.dumps(embedded, separators=(",", ":")).encode(), mtime=0))
        self.assertLessEqual(size / self.OLD_PAYLOAD_GZIP_980_2024, self.MAX_PAYLOAD_RATIO)
        self.assertAlmostEqual(size, self.PAYLOAD_GZIP_980_2024, delta=self.PAYLOAD_GZIP_980_2024 * 0.02)

    def test_a_season_with_no_games_played_has_a_start_table(self) -> None:
        """Every July: every fixture NS, no goals (all_upcoming.json). The page's Start table needs a k = 0
        row for every team, and the page picks its first team from it."""
        from data import serving_payload

        payload = serving_payload.season_payload(981, 2025)
        self.assertEqual({m["state"] for m in payload["matches"]}, {"upcoming"})
        self.assertEqual([s[0] for s in payload["snapshots"]], ["Start"])
        zero = [0, 0, 0, 0, 0, 0, 0, []]
        self.assertEqual(payload["table"], [[t["id"], *zero] for t in payload["teams"]])
        tables = serving_payload.season_tables(981, 2025)
        for view, by_k in tables.items():
            with self.subTest(view=view):
                self.assertEqual(by_k, [payload["table"]])
        self.assertEqual(self._embedded(981, 2025), payload)

    def test_the_season_tables_endpoint_equals_the_golden_files(self) -> None:
        url = reverse("data:season_tables_api")
        self.assertEqual(url, "/data/api/season/tables")
        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                response = self.client.get(url, {"league": league, "season": year})
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual(list(body), ["overall", "home", "away", "form", "ht"])
                self.assertEqual(body, _golden(f"season_{league}_{year}.json")["season_tables"])
        # Without a season, the league's latest.
        self.assertEqual(self.client.get(url, {"league": 998}).json(), _golden("season_998_2025.json")["season_tables"])
        for bad in ({}, {"season": 2025}, {"league": "x"}):
            with self.subTest(params=bad):
                self.assertEqual(self.client.get(url, bad).status_code, 400)

    def test_the_h2h_and_elo_endpoints_equal_the_golden_files(self) -> None:
        from data.serving_payload import _flip

        for pair, record in _golden("h2h.json").items():
            a, b = map(int, pair.split("-"))
            with self.subTest(pair=pair):
                self.assertEqual(self.client.get(reverse("data:h2h_api"), {"a": a, "b": b}).json(), record)
                self.assertEqual(self.client.get(reverse("data:h2h_api"), {"a": b, "b": a}).json(), _flip(record))
        bad_params: list[dict[str, int | str]] = [{"a": 1}, {"a": 1, "b": 1}, {"a": "x", "b": 2}]
        for bad in bad_params:
            self.assertEqual(self.client.get(reverse("data:h2h_api"), bad).status_code, 400)
        for league in sorted({league for league, _ in self.LEAGUE_SEASONS}):
            with self.subTest(league=league):
                response = self.client.get(reverse("data:elo_api"), {"league": league})
                self.assertEqual(response.json(), _golden(f"elo_{league}.json"))
        self.assertEqual(self.client.get(reverse("data:elo_api")).status_code, 400)

    def test_defaults_and_the_season_fallback_read_serving(self) -> None:
        from data.serving_payload import latest_season, league_season_defaults

        Season.objects.get_or_create(api_year=2026, defaults={"display": "2026/27"})  # no fixtures: not picked
        self.assertEqual(league_season_defaults(), (39, 2025))
        self.assertEqual(latest_season(998), 2025)
        self.assertIsNone(latest_season(12345))
        # The page falls back to the league's latest season when none is given.
        self.assertEqual(self._embedded_season(998), 2025)

    def test_the_page_opens_on_the_first_league_that_has_fixtures(self) -> None:
        """A new copy has an empty Premier League from a migration, before the demo league."""
        from data.serving_payload import league_season_defaults

        League.objects.update(order=F("order") + 1)
        League.objects.create(id=12345, name="Empty", order=0)
        self.assertEqual(league_season_defaults(), (39, 2025))

    def test_the_fixture_admin_is_read_only_over_serving(self) -> None:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("fixtures", "f@b.com", "pass"))
        changelist = self.client.get(reverse("admin:data_fixture_changelist"), {"league_id": 992})
        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, "Málaga")
        self.assertNotContains(changelist, "Add fixture")
        # No unfiltered COUNT(*) over every league-season on each filtered page load.
        self.assertFalse(changelist.context["cl"].show_full_result_count)
        fixture = Fixture.objects.filter(league=992, season=2025).first()
        assert fixture is not None
        self.assertEqual(fixture.pk, f"992-2025-{fixture.fixture_id}")
        change = self.client.get(reverse("admin:data_fixture_change", args=[fixture.pk]))
        self.assertEqual(change.status_code, 200)
        self.assertNotContains(change, 'name="_save"')
        self.assertEqual(self.client.get(reverse("admin:data_fixture_add")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:data_fixture_delete", args=[fixture.pk])).status_code, 403)

    def _embedded_season(self, league: int) -> int:
        import re

        response = self.client.get(reverse("data:data"), {"league": league})
        found = re.search(
            r'<script id="fd-season-data" type="application/json">(.*?)</script>', response.content.decode(), re.S
        )
        assert found is not None
        year: int = json.loads(found.group(1))["season"]["year"]
        return year
