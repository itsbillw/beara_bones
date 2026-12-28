/* The season payload reshaped for drawing, from the golden files that pin what the site serves. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";

import {
  buildModel,
  currentTable,
  lastIndex,
  resultOf,
  standings,
} from "../beara_bones/data/static/data/js/season/model.js";
import { state } from "../beara_bones/data/static/data/js/season/state.js";

const GOLDEN = new URL("../tests/fixtures/marts/golden/", import.meta.url);

beforeEach(() => {
  const golden = readFileSync(new URL("season_980_2024.json", GOLDEN), "utf8");
  state.data = JSON.parse(golden).season_payload;
  state.model = buildModel(state.data);
});

test("a result is read from the side of the team asked about", () => {
  const match = { home: 1, away: 2, hg: 0, ag: 3 };
  assert.deepEqual(resultOf(match, 1), { gf: 0, ga: 3, r: "L", home: true });
  assert.deepEqual(resultOf(match, 2), { gf: 3, ga: 0, r: "W", home: false });
  assert.equal(resultOf({ ...match, hg: 3 }, 2).r, "D");
});

test("the final table agrees with the season's results", () => {
  const table = currentTable();
  assert.equal(table.length, state.data.teams.length);
  for (const row of table) {
    const results = state.model.played
      .filter((m) => m.home === row.id || m.away === row.id)
      .map((m) => resultOf(m, row.id));
    const won = results.filter((r) => r.r === "W").length;
    const drawn = results.filter((r) => r.r === "D").length;
    assert.equal(row.p, results.length);
    assert.equal(row.pts, 3 * won + drawn);
    assert.equal(
      row.gd,
      results.reduce((gd, r) => gd + r.gf - r.ga, 0),
    );
  }
  assert.deepEqual(
    table.map((row) => row.pos),
    table.map((_, i) => i + 1),
  );
});

test("earlier tables wait for the tables endpoint", () => {
  assert.equal(standings(1, "overall"), null);
  assert.equal(standings(lastIndex(), "home"), null);
});

test("the race chart ends where the table does", () => {
  for (const row of currentTable()) {
    const series = state.model.series[row.id];
    assert.equal(series.pts[lastIndex()], row.pts);
    assert.equal(series.pos[lastIndex()], row.pos);
  }
});
