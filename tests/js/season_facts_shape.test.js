// The deterministic half of season.js, loaded under Node exactly as the page loads it.
// Run with: node --test tests/js/   (Node 18+, no packages)
"use strict";

const test = require("node:test");
const assert = require("node:assert");
const path = require("node:path");

const SeasonFacts = require(
  path.join(
    __dirname,
    "..",
    "..",
    "beara_bones",
    "data",
    "static",
    "data",
    "js",
    "season_facts.js",
  ),
);

const PALETTE = ["#111111", "#222222", "#333333"];

function match(id, round, day, home, away, hg, ag) {
  return {
    id: id,
    round: round,
    date: "2026-08-" + day + "T12:00:00Z",
    state: "played",
    home: home,
    away: away,
    hg: hg,
    ag: ag,
    hth: null,
    hta: null,
  };
}

// Four teams, three rounds. Málaga and Mallorca both win 1-0 in round 1, so the
// matchweek-1 table is decided by name, in locale order (Málaga first).
const PAYLOAD = {
  league: { name: "Test" },
  season: { label: "2026/27" },
  total_rounds: 3,
  zones: [],
  teams: [
    { id: 1, name: "Málaga" },
    { id: 2, name: "Mallorca" },
    { id: 3, name: "Celta" },
    { id: 4, name: "Deportivo" },
  ],
  matches: [
    match(1, 1, "01", 2, 4, 1, 0),
    match(2, 1, "01", 1, 3, 1, 0),
    match(3, 2, "08", 1, 2, 2, 2),
    match(4, 2, "08", 3, 4, 0, 1),
    match(5, 3, "15", 1, 4, 3, 0),
    match(6, 3, "15", 2, 3, 0, 1),
    {
      id: 7,
      round: 4,
      date: "2026-08-22T12:00:00Z",
      state: "upcoming",
      home: 4,
      away: 1,
      hg: null,
      ag: null,
      hth: null,
      hta: null,
    },
  ],
};

function order(rows) {
  return rows.map(function (r) {
    return r.id;
  });
}

test("exposes the season facts API", function () {
  [
    "buildModel",
    "compareTotals",
    "buildSnapshots",
    "tableAt",
    "addResult",
    "resultOf",
    "teamStats",
    "currentStreak",
    "seasonRecords",
  ].forEach(function (name) {
    assert.strictEqual(typeof SeasonFacts[name], "function", name);
  });
  assert.strictEqual(SeasonFacts.DAY, 86400000);
});

test("buildModel gives one snapshot per round plus the start", function () {
  const model = SeasonFacts.buildModel(PAYLOAD, PALETTE);
  assert.deepStrictEqual(
    model.snapshots.map(function (s) {
      return s.label;
    }),
    ["Start", "Matchweek 1", "Matchweek 2", "Matchweek 3"],
  );
  assert.strictEqual(model.played.length, 6);
  assert.strictEqual(model.upcoming.length, 1);
  assert.strictEqual(model.teams.get(1).color, PALETTE[0]);
  assert.strictEqual(model.teams.get(2).color, PALETTE[7 % PALETTE.length]);
});

test("tableAt orders the final overall table", function () {
  const model = SeasonFacts.buildModel(PAYLOAD, PALETTE);
  const last = model.snapshots.length - 1;
  const table = SeasonFacts.tableAt(model, last, "overall");
  assert.deepStrictEqual(order(table), [1, 2, 3, 4]);
  assert.deepStrictEqual(
    table.map(function (r) {
      return [r.p, r.w, r.d, r.l, r.gf, r.ga, r.gd, r.pts, r.pos];
    }),
    [
      [3, 2, 1, 0, 6, 2, 4, 7, 1],
      [3, 1, 1, 1, 3, 3, 0, 4, 2],
      [3, 1, 0, 2, 1, 2, -1, 3, 3],
      [3, 1, 0, 2, 1, 4, -3, 3, 4],
    ],
  );
});

test("tableAt breaks a matchweek-1 tie by locale name order", function () {
  const model = SeasonFacts.buildModel(PAYLOAD, PALETTE);
  assert.deepStrictEqual(
    order(SeasonFacts.tableAt(model, 1, "overall")),
    [1, 2, 3, 4],
  );
});

test("currentStreak reads the last results", function () {
  const model = SeasonFacts.buildModel(PAYLOAD, PALETTE);
  const malaga = SeasonFacts.teamStats(model, 1);
  assert.deepStrictEqual(
    malaga.results.map(function (r) {
      return r.r;
    }),
    ["W", "D", "W"],
  );
  assert.deepStrictEqual(SeasonFacts.currentStreak(malaga.results), {
    tone: "w",
    text: "Won last time out",
  });
  assert.deepStrictEqual(malaga.streak, {
    tone: "w",
    text: "Won last time out",
  });
  assert.deepStrictEqual(
    SeasonFacts.currentStreak(SeasonFacts.teamStats(model, 4).results),
    { tone: "l", text: "Lost last time out" },
  );
  assert.strictEqual(malaga.upcoming.length, 1);
});

test("seasonRecords returns the biggest win, the goal-fest and the runs", function () {
  const model = SeasonFacts.buildModel(PAYLOAD, PALETTE);
  const rec = SeasonFacts.seasonRecords(model);
  assert.strictEqual(rec.biggest.id, 5);
  assert.strictEqual(rec.goalfest.id, 3);
  assert.strictEqual(rec.runs.length, 4);
  assert.deepStrictEqual(rec.runs[0], {
    id: 1,
    win: 1,
    unbeaten: 3,
    clean: 2,
    gf: 6,
    ga: 2,
    homePpg: 7 / 3,
    awayPpg: 0,
    formPpg: 7 / 3,
  });
});
