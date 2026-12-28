/* What each page and game of the fixtures card says, on small made-up seasons. */
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  alsoComing,
  buildFixtures,
  canChange,
  countsText,
  dateRange,
  kindOf,
  movesOf,
  roundName,
  rowOf,
  scoresAreOld,
  tagOf,
} from "../beara_bones/data/static/data/js/season/fixtures_model.js";

const NOW = new Date("2025-12-27T18:00Z");
const LATER = new Date("2025-12-28T15:00Z");

let nextId = 0;
/* A match as buildModel gives it, with what the card adds. */
const game = (overrides = {}) => ({
  id: ++nextId,
  round: 17,
  home: 1,
  away: 2,
  when: new Date("2025-12-27T15:00Z"),
  state: "upcoming",
  status: "NS",
  venue: "Old Trafford",
  hg: null,
  ag: null,
  hth: null,
  hta: null,
  rearranged: false,
  name: null,
  leg: null,
  ...overrides,
});

const ROWS = [
  // what, overrides, kind, middle, label, extra, winner
  [
    "played",
    { state: "played", status: "FT", hg: 2, ag: 0, hth: 1, hta: 0 },
    "played",
    "2–0",
    "",
    "Half time 1–0",
    1,
  ],
  [
    "played, no half-time score",
    { state: "played", status: "FT", hg: 1, ag: 1, hth: null },
    "played",
    "1–1",
    "",
    "",
    null,
  ],
  ["to come", { when: LATER }, "to come", null, "", "Old Trafford", null],
  [
    "time not fixed",
    { when: LATER, status: "TBD" },
    "to come",
    "TBC",
    "",
    "Old Trafford",
    null,
  ],
  ["no date", { when: null }, "to come", "TBC", "", "Old Trafford", null],
  ["no result yet", {}, "awaiting", null, "Result not in yet", "", null],
  [
    "in play",
    { state: "live", status: "2H", hg: 1, ag: 0 },
    "in play",
    "1–0",
    "In play at the last update",
    "",
    null,
  ],
  [
    "suspended",
    { state: "live", status: "SUSP", hg: 1, ag: 0 },
    "suspended",
    "1–0",
    "Suspended",
    "",
    null,
  ],
  [
    "interrupted, no score",
    { state: "live", status: "INT", hg: null, ag: null },
    "suspended",
    "–",
    "Suspended",
    "",
    null,
  ],
  ["postponed", { status: "PST" }, "postponed", "P", "Postponed", "", null],
  [
    "rearranged, to come",
    { when: LATER, rearranged: true },
    "to come",
    null,
    "Rearranged",
    "",
    null,
  ],
  [
    "rearranged, no result",
    { rearranged: true },
    "awaiting",
    null,
    "Rearranged, result not in yet",
    "",
    null,
  ],
  [
    "rearranged, played",
    { rearranged: true, state: "played", status: "FT", hg: 0, ag: 3 },
    "played",
    "0–3",
    "Rearranged",
    "",
    2,
  ],
  [
    "cancelled",
    { state: "cancelled", status: "CANC" },
    "cancelled",
    "–",
    "Cancelled",
    "",
    null,
  ],
  [
    "abandoned",
    { state: "cancelled", status: "ABD" },
    "abandoned",
    "–",
    "Abandoned",
    "",
    null,
  ],
  [
    "awarded",
    { state: "played", status: "AWD", hg: 3, ag: 0 },
    "played",
    "3–0",
    "Awarded",
    "",
    1,
  ],
  [
    "walkover",
    { state: "played", status: "WO", hg: 3, ag: 0 },
    "played",
    "3–0",
    "Awarded",
    "",
    1,
  ],
  [
    "extra time",
    {
      state: "played",
      status: "AET",
      hg: 2,
      ag: 1,
      name: "Semi-finals",
      leg: 2,
    },
    "played",
    "2–1",
    "Semi-final, second leg, after extra time",
    "",
    1,
  ],
  [
    "penalties",
    { state: "played", status: "PEN", hg: 1, ag: 1, name: "Final", leg: null },
    "played",
    "1–1",
    "Final, decided on penalties",
    "",
    null,
  ],
];
for (const [what, overrides, kind, middle, label, extra, winner] of ROWS)
  test(`a game: ${what}`, () => {
    const g = game(overrides);
    assert.equal(kindOf(g, NOW), kind);
    assert.deepEqual(rowOf(g, NOW), { middle, label, extra, winner });
  });

test("play-off rounds have short names", () => {
  const names = {
    "Promotion Play-offs - Semi-finals": "Semi-final",
    "Promotion Play-offs - Semi Final": "Semi-final",
    "Semi-finals": "Semi-final",
    "Promotion Play-offs - Final": "Final",
    Finals: "Final",
    Final: "Final",
    "Relegation Round": "Relegation Round",
    "Play-offs - Eliminator A": "Eliminator A",
    "": "",
  };
  for (const [name, short] of Object.entries(names))
    assert.equal(roundName(name), short);
});

test("after penalties neither club is the winner, whatever the game's score", () => {
  const g = game({ state: "played", status: "PEN", hg: 1, ag: 0 });
  assert.equal(rowOf(g, NOW).winner, null);
});

test("the counts add up", () => {
  const games = ROWS.map(([, overrides]) => game(overrides));
  const text = countsText(games, NOW);
  assert.equal(
    text,
    "7 played, 1 in play, 2 awaiting results, 4 to come, 1 postponed, 2 suspended, 1 cancelled, 1 abandoned",
  );
  assert.equal(
    text.match(/\d+/g).reduce((sum, n) => sum + Number(n), 0),
    games.length,
  );
  assert.equal(
    countsText([game({ state: "played", status: "FT", hg: 1, ag: 0 })], NOW),
    "all played",
  );
});

test("date ranges", () => {
  const range = (a, b, month = "short") =>
    dateRange(new Date(a), new Date(b), month, "en-GB");
  assert.equal(range("2026-12-26T10:00Z", "2026-12-27T10:00Z"), "26 to 27 Dec");
  assert.equal(
    range("2026-12-26T10:00Z", "2026-12-27T10:00Z", "long"),
    "26 to 27 December",
  );
  assert.equal(
    range("2026-04-30T10:00Z", "2026-05-02T10:00Z"),
    "30 Apr to 2 May",
  );
  assert.equal(range("2026-12-26T10:00Z", "2026-12-26T10:30Z"), "26 Dec");
});

test("a range across New Year shows no years, in any language", () => {
  const newYear = (month, locale) =>
    dateRange(
      new Date("2026-12-30T10:00Z"),
      new Date("2027-01-02T10:00Z"),
      month,
      locale,
    );
  assert.equal(newYear("short", "en-GB"), "30 Dec to 2 Jan");
  assert.equal(newYear("long", "en-GB"), "30 December to 2 January");
  assert.equal(newYear("short", "en-US"), "Dec 30 to Jan 2");
  assert.equal(newYear("long", "fr-FR"), "30 décembre to 2 janvier");
});

test("dates are the visitor's own", () => {
  const before = process.env.TZ;
  try {
    process.env.TZ = "Pacific/Auckland";
    const evening = new Date("2026-12-26T19:30Z");
    assert.equal(dateRange(evening, evening, "short", "en-GB"), "27 Dec");
  } finally {
    if (before === undefined) delete process.env.TZ;
    else process.env.TZ = before;
  }
});

// ---------------------------------------------------------------- pages

const day = (date) => new Date(`${date}T15:00Z`);
const played = (round, date, overrides = {}) =>
  game({
    round,
    when: day(date),
    state: "played",
    status: "FT",
    hg: 1,
    ag: 0,
    ...overrides,
  });
const toCome = (round, date, overrides = {}) =>
  game({ round, when: day(date), ...overrides });

/* A match as the payload carries it: without what the card adds. */
const bare = ({ rearranged, name, leg, ...match }) => match;
/* A play-off game as the payload carries it: a date string, no round, a name. */
const playoff = (date, overrides = {}) => {
  const { when, round, rearranged, ...rest } = game({
    state: "played",
    status: "FT",
    hg: 1,
    ag: 0,
    name: "Final",
    ...overrides,
  });
  return { ...rest, date: date && `${date}T15:00:00+00:00` };
};

/* The model and the payload's `fixtures`; `rearranged` is read off the games. */
const season = (games, card = {}) => [
  { matches: games.map(bare) },
  {
    open: games[0].round,
    results: null,
    rearranged: games.flatMap((g, i) => (g.rearranged ? [i] : [])),
    moves: null,
    playoffs: [],
    ...card,
  },
];
const build = (games, card) => buildFixtures(...season(games, card));
const ids = (games) => games.map((g) => g.id);

test("pages run in round order, with the play-offs last", () => {
  const games = [
    toCome(10, "2026-01-10"),
    played(2, "2025-08-23"),
    played(9, "2026-01-03"),
  ];
  const { pages } = build(games, { playoffs: [playoff("2026-05-23")] });
  assert.deepEqual(
    pages.map((p) => [p.key, p.round, p.title]),
    [
      ["2", 2, "Matchweek 2"],
      ["9", 9, "Matchweek 9"],
      ["10", 10, "Matchweek 10"],
      ["playoffs", null, "Play-offs"],
    ],
  );
});

test("open and results point at the right pages", () => {
  const games = [played(16, "2025-12-20"), toCome(17, "2025-12-28")];
  const card = { open: 17, results: 16, playoffs: [playoff("2026-05-23")] };
  const weekly = build(games, card);
  assert.deepEqual([weekly.open, weekly.results], [1, 0]);
  const after = build(games, { ...card, open: "playoffs", results: null });
  assert.deepEqual([after.open, after.results], [2, null]);
});

test("a play-off game has a date, a name and a leg", () => {
  const { pages } = build([played(1, "2025-08-16")], {
    playoffs: [
      playoff("2026-05-10", { name: "Semi-finals", leg: 1 }),
      playoff(null, { name: "" }),
    ],
  });
  const [first, second] = pages.at(-1).games;
  assert.deepEqual(
    [first.when, first.name, first.leg, first.rearranged, first.round],
    [day("2026-05-10"), "Semi-finals", 1, false, null],
  );
  assert.deepEqual([second.when, second.name, second.leg], [null, null, null]);
});

test("a match on a matchweek page has no name or leg, and may be rearranged", () => {
  const games = [
    played(1, "2025-08-16"),
    toCome(1, "2025-09-30", {
      rearranged: true,
    }),
  ];
  const { pages } = build(games);
  assert.deepEqual(
    pages[0].games.map((g) => [g.rearranged, g.name, g.leg]),
    [
      [false, null, null],
      [true, null, null],
    ],
  );
});

test("12 games in, 12 games on the page", () => {
  const games = Array.from({ length: 12 }, () => toCome(1, "2026-01-10"));
  assert.equal(build(games).pages[0].games.length, 12);
});

test("games sort by date, and an undated one comes last", () => {
  const games = [
    toCome(1, "2026-01-11"),
    toCome(1, "2026-01-10", { when: null }),
    toCome(1, "2026-01-10"),
  ];
  const [page] = build(games).pages;
  assert.deepEqual(ids(page.games), ids([games[2], games[0], games[1]]));
  assert.deepEqual(
    [page.from, page.to],
    [day("2026-01-10"), day("2026-01-11")],
  );
});

test("a page's dates leave out games that moved or never finished", () => {
  const games = [
    played(1, "2025-08-16"),
    played(1, "2025-08-17"),
    played(1, "2025-10-01", { rearranged: true }),
    toCome(1, "2025-07-01", { status: "PST" }),
    game({
      round: 1,
      when: day("2025-07-02"),
      state: "cancelled",
      status: "CANC",
    }),
    game({
      round: 1,
      when: day("2025-10-02"),
      state: "cancelled",
      status: "ABD",
    }),
  ];
  const [page] = build(games).pages;
  assert.deepEqual(
    [page.from, page.to],
    [day("2025-08-16"), day("2025-08-17")],
  );
});

test("a page where every game moved keeps their dates", () => {
  const games = [
    toCome(1, "2025-09-03", { status: "PST" }),
    toCome(1, "2025-10-01", { rearranged: true }),
  ];
  const [page] = build(games).pages;
  assert.deepEqual(
    [page.from, page.to],
    [day("2025-09-03"), day("2025-10-01")],
  );
});

test("a page with no dates at all has none", () => {
  const [page] = build([game({ when: null })]).pages;
  assert.deepEqual([page.from, page.to], [null, null]);
});

test("a match without a matchweek is on no page", () => {
  const games = [played(1, "2025-08-16"), played(null, "2025-08-17")];
  const { pages } = build(games);
  assert.deepEqual(
    pages.map((p) => [p.key, p.games.length]),
    [["1", 1]],
  );
});

test("no card or no games is nothing to show", () => {
  const [model, card] = season([played(1, "2025-08-16")]);
  assert.equal(buildFixtures(model, null), null);
  assert.equal(buildFixtures({ matches: [] }, card), null);
});

test("a card that opens on a page that doesn't exist throws, naming it", () => {
  const games = [played(1, "2025-08-16")];
  assert.throws(() => build(games, { open: 7 }), /matchweek 7\b/);
  assert.throws(() => build(games, { open: "playoffs" }), /play-offs/);
});

test("the tag is Up next, then Under way, then nothing", () => {
  const upNext = build([toCome(1, "2025-12-28"), toCome(1, "2025-12-29")]);
  assert.equal(tagOf(upNext.pages[0], NOW), "Up next");
  for (const begun of [
    played(1, "2025-12-27"),
    toCome(1, "2025-12-27"), // kicked off, no result yet
    toCome(1, "2025-12-28", { state: "live", status: "1H" }),
  ]) {
    const { pages } = build([begun, toCome(1, "2025-12-29")]);
    assert.equal(tagOf(pages[0], NOW), "Under way");
  }
  const done = build([
    played(1, "2025-12-20"),
    game({ round: 1, state: "cancelled", status: "CANC" }),
  ]);
  assert.equal(tagOf(done.pages[0], NOW), null);
});

test("a postponed game's old date doesn't make its page Under way", () => {
  const { pages } = build([
    toCome(1, "2025-12-20", { status: "PST" }),
    toCome(1, "2025-12-28"),
  ]);
  assert.equal(tagOf(pages[0], NOW), "Up next");
});

test("a finished matchweek with a game still postponed has no tag", () => {
  const { pages } = build([
    played(1, "2025-12-20"),
    toCome(1, "2025-12-20", { status: "PST" }),
  ]);
  assert.equal(tagOf(pages[0], NOW), null);
});

test("dates and times can change only after the page that opens", () => {
  const fixtures = build(
    [
      toCome(16, "2025-12-28"),
      toCome(17, "2025-12-29"),
      toCome(18, "2026-01-03"),
      played(19, "2025-12-20"),
    ],
    { open: 17 },
  );
  assert.deepEqual(
    fixtures.pages.map((_, i) => canChange(fixtures, i, NOW)),
    [false, false, true, false],
  );
  const finished = build([played(46, "2025-05-03")], {
    open: 46,
    playoffs: [playoff("2025-05-24")],
  });
  assert.equal(canChange(finished, 1, NOW), false);
});

test("a rearranged game due before the opening page ends is also coming up", () => {
  const due = toCome(15, "2025-12-30", { rearranged: true });
  const games = [
    toCome(14, "2026-01-13", { rearranged: true }), // due after it
    due,
    toCome(16, "2025-12-27", { rearranged: true }), // already kicked off
    toCome(16, "2025-12-31"), // not rearranged
    toCome(17, "2025-12-28"),
    toCome(17, "2026-01-01"),
    toCome(17, "2025-12-29", { rearranged: true }), // on the page already
  ];
  const fixtures = build(games, { open: 17 });
  const also = alsoComing(fixtures, NOW);
  assert.deepEqual(ids(also), [due.id]);
  assert.equal(also[0].round, 15);
});

test("nothing is also coming up when the opening page has no dates", () => {
  const games = [
    toCome(15, "2025-12-30", { rearranged: true }),
    game({ when: null }),
  ];
  assert.deepEqual(alsoComing(build(games, { open: 17 }), NOW), []);
});

test("the whole of the opening page's last day counts, in the visitor's time zone", () => {
  // The dates here have no "Z", so they are in the time zone in force.
  const due = () => {
    const at = (when, overrides) =>
      game({ when: new Date(when), ...overrides });
    const moved = (when) => at(when, { round: 5, rearranged: true });
    const games = [
      moved("2026-01-11T21:00"),
      moved("2026-01-12T00:30"),
      at("2026-01-10T15:00", { round: 9 }),
      at("2026-01-11T15:00", { round: 9 }),
    ];
    return alsoComing(build(games, { open: 9 }), NOW).map((g) => g.when);
  };
  const before = process.env.TZ;
  try {
    for (const zone of [
      "Europe/London",
      "Pacific/Auckland",
      "America/New_York",
    ]) {
      process.env.TZ = zone;
      assert.deepEqual(due(), [new Date("2026-01-11T21:00")], zone);
    }
  } finally {
    if (before === undefined) delete process.env.TZ;
    else process.env.TZ = before;
  }
});

test("a page says its scores are old while one is still to come in", () => {
  const old = (...games) => scoresAreOld(build(games).pages[0], NOW);
  const done = played(1, "2025-12-27");
  const next = toCome(1, "2025-12-28");
  assert.equal(old(done, toCome(1, "2025-12-27")), true); // waiting for its result
  assert.equal(old(next, toCome(1, "2025-12-27", { state: "live" })), true);
  assert.equal(old(done), false);
  assert.equal(old(done, next), false);
  assert.equal(old(next), false);
});

const TEAMS = new Map(
  [11, 12, 13, 18, 19].map((id) => [id, { id, name: `Club ${id}` }]),
);
const lines = (moves) =>
  movesOf({ moves }, TEAMS).map(({ label, clubs }) => [
    label,
    clubs.map(({ team, note }) => [team.name, note]),
  ]);

test("who went up and down, with the play-offs' part", () => {
  assert.deepEqual(
    lines({ up: [11, 12, 13], down: [18, 19], playoffs: [13, 18] }),
    [
      [
        "Went up",
        [
          ["Club 11", ""],
          ["Club 12", ""],
          ["Club 13", "won the play-offs"],
        ],
      ],
      [
        "Went down",
        [
          ["Club 18", "lost the play-offs"],
          ["Club 19", ""],
        ],
      ],
    ],
  );
});

test("an empty line is dropped, and unknown moves give none", () => {
  assert.deepEqual(lines({ up: [], down: [19], playoffs: [] }), [
    ["Went down", [["Club 19", ""]]],
  ]);
  assert.deepEqual(lines(null), []);
});
