/* The projection's maths: `npm test`, or `node --test js_tests/goals_model.test.js`. */
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  expectedPoints,
  fitStrengths,
  matchProbs,
  simulate,
} from "../beara_bones/data/static/data/js/season/goals_model.js";

const IDS = [1, 2, 3, 4];
const near = (actual, expected, within = 1e-9) =>
  assert.ok(
    Math.abs(actual - expected) <= within,
    `${actual} is not within ${within} of ${expected}`,
  );
const sum = (numbers) => numbers.reduce((a, b) => a + b, 0);

/* Every pair home and away; team 1 always wins 3-0, the rest draw 1-1. */
const RESULTS = IDS.flatMap((home) =>
  IDS.filter((away) => away !== home).map((away) => {
    if (home === 1) return { home, away, hg: 3, ag: 0 };
    if (away === 1) return { home, away, hg: 0, ag: 3 };
    return { home, away, hg: 1, ag: 1 };
  }),
);
const level = Object.fromEntries(
  IDS.map((id) => [id, { pts: 0, gd: 0, gf: 0 }]),
);

test("with no games every team is average", () => {
  const fit = fitStrengths([], IDS);
  for (const id of IDS) {
    near(fit.att[id], 1);
    near(fit.def[id], 1);
  }
  assert.deepEqual([fit.homeAvg, fit.awayAvg], [1.5, 1.2]);
  assert.equal(fit.eloPrior, false);
});

test("a team that keeps winning rates best, and ratings average one", () => {
  const fit = fitStrengths(RESULTS, IDS);
  for (const id of [2, 3, 4]) {
    assert.ok(fit.att[1] > fit.att[id]);
    assert.ok(fit.def[1] < fit.def[id]); // fewer conceded is better
  }
  near(sum(IDS.map((id) => fit.att[id])) / 4, 1);
  near(sum(IDS.map((id) => fit.def[id])) / 4, 1);
});

test("goals narrow the doubt about a rating", () => {
  const before = fitStrengths([], IDS);
  const after = fitStrengths(RESULTS, IDS);
  assert.ok(after.attSd[1] < before.attSd[1]);
  assert.ok(after.attSd[1] < after.attSd[2]); // team 1 scored more, so it is better known
});

test("Elo ratings set the starting strengths, unless they say nothing", () => {
  const rated = fitStrengths([], IDS, { 1: 1700, 2: 1500, 3: 1500, 4: 1300 });
  assert.equal(rated.eloPrior, true);
  assert.ok(rated.att[1] > rated.att[2] && rated.att[2] > rated.att[4]);
  const same = { 1: 1500, 2: 1500, 3: 1500, 4: 1500 };
  assert.equal(fitStrengths([], IDS, same).eloPrior, false);
  assert.equal(fitStrengths([], IDS, { 1: 1700 }).eloPrior, false); // too few teams rated
});

// Known fault, there since the Elo prior was added: the gap is applied twice, so 100 points
// gives 0.755 here, not Elo's 0.640. Putting it right changes the odds on the site.
test(
  "an Elo gap gives the expected result Elo itself gives",
  {
    todo: "the gap counts twice in fitStrengths",
  },
  () => {
    for (const gap of [50, 100, 200, 300]) {
      const fit = fitStrengths([], [1, 2], { 1: 1500 + gap, 2: 1500 });
      fit.homeAvg = fit.awayAvg = 1.35; // no home advantage, as in the plain Elo formula
      const p = matchProbs(fit, 1, 2);
      near(p.home + p.draw / 2, 1 / (1 + 10 ** (-gap / 400)), 0.01);
    }
  },
);

test("a match's chances add up to one and favour the better side at home", () => {
  const fit = fitStrengths(RESULTS, IDS);
  for (const home of IDS)
    for (const away of IDS) {
      if (home === away) continue;
      const p = matchProbs(fit, home, away);
      near(p.home + p.draw + p.away, 1);
    }
  const strong = matchProbs(fit, 1, 2);
  assert.ok(strong.home > strong.away);
});

test("the league's home advantage shows in an even match", () => {
  const even = matchProbs(fitStrengths([], IDS), 1, 2);
  assert.ok(even.home > even.away);
});

test("each game shares between two and three expected points", () => {
  const fit = fitStrengths(RESULTS, IDS);
  const total = sum(Object.values(expectedPoints(fit, RESULTS, IDS)));
  assert.ok(total > 2 * RESULTS.length && total < 3 * RESULTS.length);
});

test("a simulated season is a proper set of odds, the same on every load", () => {
  const fit = fitStrengths(RESULTS, IDS);
  const run = () => simulate(fit, level, RESULTS, IDS, 2000, 39);
  const odds = run();
  for (const id of IDS) near(sum(odds[id].posProb), 1);
  for (let pos = 0; pos < 4; pos++)
    near(sum(IDS.map((id) => odds[id].posProb[pos])), 1);
  for (const id of IDS) {
    assert.ok(odds[id].lowPts <= odds[id].meanPts);
    assert.ok(odds[id].meanPts <= odds[id].highPts);
  }
  assert.ok(odds[1].posProb[0] > 0.5);
  assert.deepEqual(run(), odds);
});

test("with nothing left to play, the table is the answer", () => {
  const table = {
    1: { pts: 4, gd: 1, gf: 3 },
    2: { pts: 9, gd: 0, gf: 3 },
    3: { pts: 4, gd: 2, gf: 3 }, // above team 1 on goal difference
    4: { pts: 0, gd: 0, gf: 0 },
  };
  const odds = simulate(fitStrengths([], IDS), table, [], IDS, 50);
  assert.deepEqual(odds[2].posProb, [1, 0, 0, 0]);
  assert.deepEqual(odds[3].posProb, [0, 1, 0, 0]);
  assert.deepEqual(odds[1].posProb, [0, 0, 1, 0]);
  assert.deepEqual(odds[4], {
    posProb: [0, 0, 0, 1],
    meanPts: 0,
    lowPts: 0,
    highPts: 0,
  });
});
