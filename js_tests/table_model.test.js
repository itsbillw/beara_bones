/* What the league table's letters, footnotes and key say, on made-up facts. */
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  changeText,
  checkedFacts,
  deductionText,
  keyText,
  lettersText,
  placesText,
  takenOff,
} from "../beara_bones/data/static/data/js/season/table_model.js";

// [team, the matchweek it counts from, points, reason], in date order.
const facts = {
  final: true, waiting: false, notes: [], letters: { 1: "CP", 2: "P", 3: "R" },
  deductions: [
    [1, 15, 10, "broke spending rules"], [2, 0, 1, "crowd trouble"], [3, 4, 12, "went into administration"],
    [3, 9, 9, "broke spending rules"], [4, 18, 2, "match-fixing case"], [4, 22, -2, "match-fixing case"],
    [1, 30, -4, "broke spending rules"], [1, 36, 2, "broke spending rules"],
  ],
}; // prettier-ignore
const text = (team, k) => deductionText(facts, team, k);

test("the points off are the net ones at the matchweek on show", () => {
  assert.deepEqual(
    [14, 15, 29, 30, 36].map((k) => takenOff(facts, 1, k)),
    [0, 10, 10, 6, 8],
  );
  assert.equal(takenOff(facts, 5, 38), 0);
  assert.equal(takenOff(null, 1, 38), 0);
});

test("a footnote gives the net points at the matchweek on show", () => {
  assert.equal(text(1, 14), null);
  assert.equal(
    text(1, 15),
    "10 points taken off (broke spending rules), 4 later given back",
  );
  assert.equal(text(1, 30), "6 points taken off (broke spending rules)");
  assert.equal(text(1, 38), "8 points taken off (broke spending rules)");
  assert.equal(text(2, 0), "1 point taken off (crowd trouble)");
  assert.equal(
    text(3, 9),
    "21 points taken off (went into administration; broke spending rules)",
  );
  assert.equal(
    text(4, 20),
    "2 points taken off (match-fixing case), later given back",
  );
  assert.equal(text(4, 22), null);
  assert.equal(deductionText(null, 1, 38), null);
});

test("a footnote leaves out the reason of points that were given back", () => {
  const rulings = {
    ...facts,
    deductions: [
      [1, 3, 5, "paid wages late"],
      [1, 8, -5, "paid wages late"],
      [1, 12, 3, "crowd trouble"],
    ],
  };
  assert.equal(
    deductionText(rulings, 1, 12),
    "3 points taken off (crowd trouble)",
  );
});

test("the race says what changed at the matchweek it happened", () => {
  const changed = (team, k) => changeText(facts, team, k);
  assert.deepEqual([14, 15, 30, 36].map((k) => changed(1, k)),
    [null, "10 points taken off", "4 points given back", "2 points taken off"]); // prettier-ignore
  assert.equal(changed(2, 0), "1 point taken off");
  assert.equal(changeText(null, 1, 15), null);
});

test("the key names the letters in use, or says that they are still to come", () => {
  assert.equal(keyText(facts), "C champion · P promoted · R relegated");
  assert.equal(keyText({ ...facts, letters: { 1: "C" }, waiting: true }),
    "C champion · P and R will show once next season's fixtures are in"); // prettier-ignore
  assert.equal(
    keyText({ ...facts, letters: {}, waiting: true }), // the top two were level, so there is no C
    "P and R will show once next season's fixtures are in",
  );
  assert.equal(keyText({ ...facts, letters: {} }), "");
  assert.equal(keyText(null), "");
  assert.equal(lettersText("CP"), "champion, promoted");
});

test("a key to the colours says which places each one covers", () => {
  const zone = { from: 1, to: 2, label: "Automatic promotion" };
  assert.equal(placesText(zone), "1–2 Automatic promotion");
  assert.equal(
    placesText({ from: 18, to: 18, label: "Relegation play-off" }),
    "18 Relegation play-off",
  );
});

test("facts of the wrong shape are left out", () => {
  assert.equal(checkedFacts(facts), facts);
  assert.equal(checkedFacts(null), null);
  assert.equal(checkedFacts(undefined), null);
  for (const wrong of [
    { final: "yes" },
    { waiting: null },
    { letters: 7 },
    { letters: null },
    { letters: { 1: "X" } },
    { deductions: "x" },
    { deductions: [[1, 15, "10", "broke spending rules"]] },
    { deductions: [[1, 15, 10]] },
    { deductions: [null] },
    { notes: "x" },
    { notes: [7] },
  ])
    assert.equal(
      checkedFacts({ ...facts, ...wrong }),
      null,
      JSON.stringify(wrong),
    );
});
