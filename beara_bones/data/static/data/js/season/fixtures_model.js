/*
 * What each page and game of the "Fixtures and results" card says, kept apart from the
 * drawing in fixtures.js. The football facts (which page opens, which games are rearranged,
 * who went up and down) come in the season payload's `fixtures`; this only puts them into
 * pages and words.
 *
 * Pure functions: nothing here touches the page, and `now` is always passed in.
 * `make test-js` tests them.
 */

/**
 * @typedef {{id: number, name: string, short?: string, crest?: string | null}} Team
 * @typedef {{id: number, round: number | null, home: number, away: number,
 *   hg: number | null, ag: number | null, hth: number | null, hta: number | null,
 *   state: string, status: string, venue: string, when: Date | null}} Match
 *   A match as buildModel gives it.
 * @typedef {Match & {rearranged: boolean, name: string | null, leg: number | null}} Game
 *   name and leg: play-offs only.
 * @typedef {Omit<Match, "when" | "round"> & {date: string | null, name: string, leg: number | null}} PlayoffGame
 * @typedef {{up: number[], down: number[], playoffs: number[]}} Moves
 * @typedef {{open: number | "playoffs", results: number | null, rearranged: number[],
 *   moves: Moves | null, playoffs: PlayoffGame[]}} Card  What is read here of the payload's `fixtures`.
 * @typedef {{key: string, round: number | null, title: string, games: Game[],
 *   from: Date | null, to: Date | null}} Page
 * @typedef {{pages: Page[], open: number, results: number | null}} Fixtures
 *   open and results are indexes into pages.
 * @typedef {"played" | "in play" | "awaiting" | "to come" | "postponed" | "suspended"
 *   | "cancelled" | "abandoned"} Kind
 */

// ---------------------------------------------------------------- pages

/* A game that moved or never finished: its date says little about when its page is on. */
/** @param {Game} game */
const offDate = (game) =>
  game.rearranged || game.status === "PST" || game.state === "cancelled";

/* The games that date a page; all of them when every one moved or never finished. */
/** @param {Game[]} games */
function dating(games) {
  const kept = games.filter((g) => !offDate(g));
  return kept.length ? kept : games;
}

/**
 * @param {number | null} round  Null for the play-offs.
 * @param {Game[]} games
 * @returns {Page}
 */
function pageOf(round, games) {
  // By date, undated last; the sort is stable, so ties keep the payload's order.
  const sorted = [...games].sort(
    (a, b) =>
      (a.when ? a.when.getTime() : Number.MAX_VALUE) -
      (b.when ? b.when.getTime() : Number.MAX_VALUE),
  );
  const dates = dating(sorted).flatMap((g) => (g.when ? [g.when] : []));
  return {
    key: round === null ? "playoffs" : String(round),
    round: round,
    title: round === null ? "Play-offs" : `Matchweek ${round}`,
    games: sorted,
    from: dates[0] || null,
    to: dates[dates.length - 1] || null,
  };
}

/**
 * The card's pages, matchweeks in order and then the play-offs; null without a card or games.
 *
 * @param {{matches: Match[]}} model  From buildModel.
 * @param {Card | null | undefined} card  The payload's `fixtures`.
 * @returns {Fixtures | null}
 */
export function buildFixtures(model, card) {
  if (!card) return null;
  const rearranged = new Set(card.rearranged);
  /** @type {Map<number, Game[]>} */
  const weeks = new Map();
  model.matches.forEach((match, i) => {
    if (match.round === null) return;
    const games = weeks.get(match.round) || [];
    games.push({
      ...match,
      rearranged: rearranged.has(i),
      name: null,
      leg: null,
    });
    weeks.set(match.round, games);
  });
  const pages = [...weeks.keys()]
    .sort((a, b) => a - b)
    .map((round) => pageOf(round, weeks.get(round) || []));
  if (card.playoffs.length) {
    const games = card.playoffs.map((g) => ({
      ...g,
      round: null,
      when: g.date ? new Date(g.date) : null,
      rearranged: false,
      name: g.name || null,
    }));
    pages.push(pageOf(null, games));
  }
  if (!pages.length) return null;

  const indexOf = (/** @type {number | "playoffs" | null} */ key) =>
    pages.findIndex((p) => p.key === String(key));
  const open = indexOf(card.open);
  if (open < 0) {
    const name =
      card.open === "playoffs" ? "the play-offs" : `matchweek ${card.open}`;
    throw new Error(
      `The fixtures card opens on ${name}, but there is no such page`,
    );
  }
  const results = indexOf(card.results);
  return { pages, open, results: results < 0 ? null : results };
}

// ---------------------------------------------------------------- games

/** @param {Game} game @param {Date} now @returns {Kind} */
export function kindOf(game, now) {
  if (game.status === "PST") return "postponed";
  if (game.state === "cancelled")
    return game.status === "ABD" ? "abandoned" : "cancelled";
  if (game.state === "played") return "played";
  if (game.status === "SUSP" || game.status === "INT") return "suspended";
  if (game.state === "live") return "in play";
  return game.when && game.when <= now ? "awaiting" : "to come";
}

/* What a label says of each kind of game, and of how a played one was settled. */
/** @type {Partial<Record<Kind, string>>} */
const KIND_WORDS = {
  "in play": "in play at the last update",
  awaiting: "result not in yet",
  postponed: "postponed",
  suspended: "suspended",
  cancelled: "cancelled",
  abandoned: "abandoned",
};
/** @type {Record<string, string>} */
const PLAYED_WORDS = {
  AWD: "awarded",
  WO: "awarded",
  AET: "after extra time",
  PEN: "decided on penalties",
};

/**
 * A play-off round's name, without the supplier's name for the play-offs before it.
 *
 * @param {string} name
 */
export function roundName(name) {
  return name
    .replace(/^.* - /, "")
    .replace(/^semi[- ]finals?$/i, "Semi-final")
    .replace(/^finals$/i, "Final");
}

/** @param {Game} game @param {Kind} kind */
function labelOf(game, kind) {
  const label = [
    game.name && roundName(game.name),
    game.leg === 1 ? "first leg" : game.leg === 2 ? "second leg" : null,
    game.rearranged ? "rearranged" : null,
    kind === "played" ? PLAYED_WORDS[game.status] : KIND_WORDS[kind],
  ]
    .filter(Boolean)
    .join(", ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

/* The score, "P" or a dash; null where the kick-off time goes. */
/** @param {Game} game @param {Kind} kind */
function middleOf(game, kind) {
  if (kind === "postponed") return "P";
  if (kind === "cancelled" || kind === "abandoned") return "–";
  if (kind === "to come" || kind === "awaiting")
    return !game.when || game.status === "TBD" ? "TBC" : null;
  return game.hg === null || game.ag === null ? "–" : `${game.hg}–${game.ag}`;
}

/* The winning team, or null: after penalties neither club is. */
/** @param {Game} game @param {Kind} kind */
function winnerOf(game, kind) {
  if (kind !== "played" || game.status === "PEN") return null;
  if (game.hg === null || game.ag === null || game.hg === game.ag) return null;
  return game.hg > game.ag ? game.home : game.away;
}

/* The half-time score or the ground, which phones leave out. */
/** @param {Game} game @param {Kind} kind */
function extraOf(game, kind) {
  if (kind === "to come") return game.venue || "";
  if (kind !== "played" || game.hth === null || game.hta === null) return "";
  return `Half time ${game.hth}–${game.hta}`;
}

/**
 * One game's row: `label` shows at every width; `extra` is empty when there is a label.
 *
 * @param {Game} game
 * @param {Date} now
 * @returns {{middle: string | null, label: string, extra: string, winner: number | null}}
 */
export function rowOf(game, now) {
  const kind = kindOf(game, now);
  const label = labelOf(game, kind);
  return {
    middle: middleOf(game, kind),
    label: label,
    extra: label ? "" : extraOf(game, kind),
    winner: winnerOf(game, kind),
  };
}

// ---------------------------------------------------------------- the card's lines

/** @type {[Kind, string][]} */
const COUNTED = [
  ["played", "played"],
  ["in play", "in play"],
  ["awaiting", "awaiting results"],
  ["to come", "to come"],
  ["postponed", "postponed"],
  ["suspended", "suspended"],
  ["cancelled", "cancelled"],
  ["abandoned", "abandoned"],
];

/** @param {Game[]} games @param {Date} now */
export function countsText(games, now) {
  const kinds = games.map((g) => kindOf(g, now));
  if (kinds.every((kind) => kind === "played")) return "all played";
  return COUNTED.map(([kind, words]) => {
    const n = kinds.filter((k) => k === kind).length;
    return n ? `${n} ${words}` : "";
  })
    .filter(Boolean)
    .join(", ");
}

/* A postponed game has no date to play on, so it doesn't keep a page's tag. */
/** @type {Kind[]} */
const UNDECIDED = ["to come", "in play", "awaiting", "suspended"];
/** @type {Kind[]} */
const BEGUN = ["played", "in play", "suspended", "awaiting"];

/** @param {Page} page @param {Date} now @returns {"Under way" | "Up next" | null} */
export function tagOf(page, now) {
  if (!page.games.some((g) => UNDECIDED.includes(kindOf(g, now)))) return null;
  const begun = dating(page.games).some((g) => BEGUN.includes(kindOf(g, now)));
  return begun ? "Under way" : "Up next";
}

/* Whether "Dates and times can change" shows: a later page with a game still to come. */
/** @param {Fixtures} fixtures @param {number} index @param {Date} now */
export function canChange(fixtures, index, now) {
  return (
    index > fixtures.open &&
    fixtures.pages[index].games.some((g) => kindOf(g, now) === "to come")
  );
}

/* Whether a score on the page may have changed since the last update. */
/** @param {Page} page @param {Date} now */
export function scoresAreOld(page, now) {
  return page.games.some((g) =>
    ["in play", "awaiting"].includes(kindOf(g, now)),
  );
}

/* Rearranged games of other matchweeks that are due by the end of the opening page's last day. */
/** @param {Fixtures} fixtures @param {Date} now @returns {Game[]} */
export function alsoComing(fixtures, now) {
  const opening = fixtures.pages[fixtures.open];
  if (!opening.to) return [];
  const end = new Date(opening.to);
  end.setHours(24, 0, 0, 0); // midnight where the visitor is
  return fixtures.pages
    .filter((page) => page !== opening)
    .flatMap((page) => page.games)
    .filter(
      (g) =>
        g.rearranged &&
        kindOf(g, now) === "to come" &&
        g.when !== null &&
        g.when > now &&
        g.when < end,
    )
    .sort((a, b) => Number(a.when) - Number(b.when));
}

/**
 * The "Went up" and "Went down" lines, clubs in the order given; a line with no club is left out.
 *
 * @param {{moves: Moves | null}} card  The payload's `fixtures`.
 * @param {Map<number, Team>} teams  The model's.
 * @returns {{label: "Went up" | "Went down", clubs: {team: Team, note: string}[]}[]}
 */
export function movesOf(card, teams) {
  const moves = card.moves;
  if (!moves) return [];
  const playedOff = new Set(moves.playoffs);
  const line = (
    /** @type {"Went up" | "Went down"} */ label,
    /** @type {number[]} */ ids,
    /** @type {string} */ note,
  ) => ({
    label,
    clubs: ids.flatMap((id) => {
      const team = teams.get(id);
      return team ? [{ team, note: playedOff.has(id) ? note : "" }] : [];
    }),
  });
  return [
    line("Went up", moves.up, "won the play-offs"),
    line("Went down", moves.down, "lost the play-offs"),
  ].filter((l) => l.clubs.length);
}

// ---------------------------------------------------------------- dates

/**
 * "26 to 27 Dec", in the visitor's own time zone. It never shows a year: each date comes once in
 * a season, and on a phone the years would push out the date.
 *
 * @param {Date} from
 * @param {Date} to
 * @param {"short" | "long"} month
 * @param {string} [locale]  The visitor's when left out.
 */
export function dateRange(from, to, month, locale) {
  // Made on each call, so that it follows the time zone in force.
  const format = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: month,
  });
  const parts = format.formatRangeToParts(from, to);
  // Across New Year the range adds the years by itself; its two ends, one at a time, don't.
  if (parts.some((part) => part.type === "year"))
    return `${format.format(from)} to ${format.format(to)}`;
  return parts
    .map((part) =>
      part.source === "shared"
        ? part.value.replace(/\s*[–-]\s*/, " to ")
        : part.value,
    )
    .join("");
}
