/*
 * What the league table says besides its rows: letters, footnotes and keys, from the season
 * payload's `table_facts` (serving_payload.py describes them). Null facts say nothing.
 *
 * Pure functions: nothing here touches the page. `make test-js` tests them.
 */

/**
 * @typedef {{final: boolean, waiting: boolean, letters: Record<string, string>,
 *   deductions: [team: number, k: number, points: number, reason: string][],
 *   notes: string[]}} Facts  Points given back are below zero.
 */

/** @type {Record<string, string>} */
const WORDS = { C: "champion", P: "promoted", R: "relegated" };

/* The facts, or null if they don't have the shape that the rest relies on. */
/** @param {any} raw @returns {Facts | null} */
export function checkedFacts(raw) {
  const sound =
    typeof raw?.final === "boolean" &&
    typeof raw.waiting === "boolean" &&
    raw.letters !== null &&
    typeof raw.letters === "object" &&
    Object.values(raw.letters).every((l) => /^[CPR]+$/.test(l)) &&
    Array.isArray(raw.deductions) &&
    raw.deductions.every(
      (/** @type {any} */ line) =>
        Array.isArray(line) &&
        line.slice(0, 3).every(Number.isInteger) &&
        typeof line[3] === "string",
    ) &&
    Array.isArray(raw.notes) &&
    raw.notes.every((/** @type {any} */ note) => typeof note === "string");
  return sound ? raw : null;
}

/* The points off a club at matchweek k, less any given back by then. */
/** @param {Facts | null} facts @param {number} team @param {number} k */
export function takenOff(facts, team, k) {
  return (facts?.deductions ?? [])
    .filter((line) => line[0] === team && line[1] <= k)
    .reduce((sum, line) => sum + line[2], 0);
}

/** @param {number} n */
const pointsOf = (n) => `${n} ${n === 1 ? "point" : "points"}`;

/* What changed at just that matchweek: "12 points taken off", "4 points given back" or null. */
/** @param {Facts | null} facts @param {number} team @param {number} k */
export function changeText(facts, team, k) {
  const off = takenOff(facts, team, k) - takenOff(facts, team, k - 1);
  if (!off) return null;
  return `${pointsOf(Math.abs(off))} ${off > 0 ? "taken off" : "given back"}`;
}

/* "10 points taken off (broke spending rules), 4 later given back"; null when none are off at k. */
/** @param {Facts | null} facts @param {number} team @param {number} k */
export function deductionText(facts, team, k) {
  const off = takenOff(facts, team, k);
  if (!facts || off <= 0) return null;
  /** @type {Map<string, number>} */
  const reasons = new Map();
  let back = 0;
  facts.deductions.forEach(([id, from, points, reason]) => {
    if (id !== team) return;
    if (from <= k) reasons.set(reason, (reasons.get(reason) ?? 0) + points);
    else if (points < 0) back -= points;
  });
  const why = [...reasons].filter(([, n]) => n > 0).map(([reason]) => reason);
  const later = back < off ? `, ${back} later` : ", later";
  return (
    `${pointsOf(off)} taken off (${why.join("; ")})` +
    (back ? `${later} given back` : "")
  );
}

/* "1–2 Automatic promotion", or "18 Relegation play-off". */
/** @param {{from: number, to: number, label: string}} zone */
export function placesText({ from, to, label }) {
  return `${from === to ? from : `${from}–${to}`} ${label}`;
}

/* A club's letters read aloud: "champion, promoted". */
/** @param {string} letters */
export function lettersText(letters) {
  return [...letters].map((letter) => WORDS[letter]).join(", ");
}

/* What the letters in use mean, and whether more are to come. */
/** @param {Facts | null} facts */
export function keyText(facts) {
  const used = Object.values(facts?.letters ?? {}).join("");
  const key = Object.keys(WORDS)
    .filter((letter) => used.includes(letter))
    .map((letter) => `${letter} ${WORDS[letter]}`);
  if (facts?.waiting)
    key.push("P and R will show once next season's fixtures are in");
  return key.join(" · ");
}
