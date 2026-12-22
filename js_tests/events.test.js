import assert from "node:assert/strict";
import { test } from "node:test";

import { emit, on } from "../beara_bones/data/static/data/js/season/events.js";

test("every listener hears an event, with what was said", () => {
  const heard = [];
  on("team:pick", (id, scroll) => heard.push(["first", id, scroll]));
  on("team:pick", (id) => heard.push(["second", id]));
  emit("team:pick", 42, true);
  emit("nobody:listens", 1);
  assert.deepEqual(heard, [
    ["first", 42, true],
    ["second", 42],
  ]);
});
