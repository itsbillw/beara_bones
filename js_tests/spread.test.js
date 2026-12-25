/* Spreading the race chart's names, so that they don't overlap and stay as near their lines as they can. */
import assert from "node:assert/strict";
import { test } from "node:test";

import { spread } from "../beara_bones/data/static/data/js/season/spread.js";

test("names that have room stay beside their lines", () => {
  assert.deepEqual(spread([20, 60, 200], 15, 16, 466), [20, 60, 200]);
});

test("names of teams that are level share the shift", () => {
  assert.deepEqual(spread([100, 100, 100], 10, 16, 466), [90, 100, 110]);
});

test("a crowd at the bottom doesn't move the leader's name", () => {
  const ys = spread([50, 300, 300, 300], 10, 16, 305);
  assert.deepEqual(ys, [50, 285, 295, 305]);
});

test("names stay on the chart, in order and apart, however bunched the teams are", () => {
  const bunched = Array.from({ length: 20 }, (_, i) => 400 + i * 3);
  for (const [ys, gap] of [
    [bunched, 15],
    [bunched.map((y) => y - 390), 15],
    [bunched, 40], // more than fits: closer together, but still on the chart
  ]) {
    const placed = spread(ys, gap, 16, 466);
    const apart = Math.min(gap, 450 / 19) - 1e-6;
    assert.ok(placed[0] >= 16 - 1e-6 && placed[19] <= 466 + 1e-6);
    for (let i = 1; i < 20; i++) assert.ok(placed[i] - placed[i - 1] >= apart);
  }
});

test("no teams, no names", () => {
  assert.deepEqual(spread([], 15, 16, 466), []);
});
