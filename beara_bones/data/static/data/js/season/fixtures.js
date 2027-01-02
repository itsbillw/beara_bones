/*
 * The "Fixtures and results" card: one matchweek, or the play-offs, at a time. fixtures_model.js
 * works out what each page and game says; this draws it and turns the pages.
 */
import { state } from "./state.js";
import {
  clear,
  dateFmt,
  el,
  longDateFmt,
  settle,
  teamButton,
  timeFmt,
} from "./dom.js";
import {
  alsoComing,
  buildFixtures,
  canChange,
  countsText,
  dateRange,
  kindOf,
  movesOf,
  rowOf,
  scoresAreOld,
  tagOf,
} from "./fixtures_model.js";
import { tableTeamButton } from "./table.js";

/** @typedef {import("./fixtures_model.js").Page} Page */
/** @typedef {import("./fixtures_model.js").Game} Game */

const card = document.getElementById("fd-fixtures");
const part = (name) => document.getElementById(`fd-fixtures-${name}`);
const pick = /** @type {HTMLSelectElement} */ (part("pick"));

// "Tue 12 January", for the "Also coming up" line.
const fullDateFmt = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "long",
});

const weekdayFmt = new Intl.DateTimeFormat(undefined, { weekday: "short" });

/** @type {import("./fixtures_model.js").Fixtures | null} */
let fixtures = null;
let shown = 0; // the page on show, an index into fixtures.pages
let clubs = new Map(); // the season's teams, and play-off clubs from other divisions

/* Draw the season's card on the page with this key, or else the usual one. Hide it when the season has none. */
/** @param {number | "playoffs" | null} [key] */
export function renderFixtures(key) {
  const facts = state.data.fixtures;
  fixtures = buildFixtures(state.model, facts);
  card.hidden = !fixtures;
  if (!fixtures) return;
  clubs = new Map(state.model.teams);
  facts.clubs.forEach((club) => {
    clubs.set(club.id, club);
  });
  clear(pick).append(
    ...fixtures.pages.map((page) =>
      el("option", {
        value: page.key,
        text: joined(page.title, datesOf(page, "short")),
      }),
    ),
  );
  part("live").textContent = "";
  const wanted = fixtures.pages.findIndex((page) => page.key === String(key));
  show(wanted < 0 ? fixtures.open : wanted);
}

/* A fault in the card hides the card, never the page. */
export function hideFixtures(error) {
  card.hidden = true;
  // The top of the page may already link here; its words still hold.
  const link = document.querySelector("#fd-kpis .fd-kpi-jump");
  link?.replaceWith(link.textContent);
  console.error("The fixtures card could not be drawn:", error);
}

const joined = (...texts) => texts.filter(Boolean).join(" · ");

/** @param {Page} page @param {"short" | "long"} month */
const datesOf = (page, month) =>
  page.from && page.to ? dateRange(page.from, page.to, month) : "";

/* "matchweek 17", or "the play-offs", inside a sentence. */
/** @param {Page} page */
const nameOf = (page) =>
  page.round === null ? "the play-offs" : page.title.toLowerCase();

function show(index) {
  const now = new Date();
  const { pages, open, results } = fixtures;
  const page = pages[index];
  shown = index;
  pick.value = page.key;
  aim("prev", pages[index - 1], "Previous", "No earlier matchweek");
  aim("next", pages[index + 1], "Next", "No later matchweek");

  // A finished season's matchweeks have no more results coming, though a game may still lack one.
  const over = page.round !== null && state.data.fixtures.finished;
  const tag = index === open && !over ? tagOf(page, now) : null;
  put("tag", tag);
  put("sub", joined(datesOf(page, "long"), countsText(page.games, now)));
  if (index !== open) put("jump", `Back to ${nameOf(pages[open])}`);
  else if (tag === "Up next" && results !== null)
    put("jump", `See ${nameOf(pages[results])}'s results`);
  else put("jump", null);

  clear(part("list")).append(
    ...page.games.map((game) => gameRow(game, now, index === open)),
  );
  clear(part("after")).append(...linesAfter(index, now));
}

/* Set a part's words, or hide it when it has none. */
function put(name, text) {
  part(name).textContent = text || "";
  part(name).hidden = !text;
}

/*
 * Point an arrow at a page. At either end there is none: the arrow stays, greyed out, and stays
 * focusable, so that someone who got there by keyboard keeps their place.
 */
/** @param {string} name @param {Page | undefined} page @param {string} word @param {string} none */
function aim(name, page, word, none) {
  const arrow = part(name);
  arrow.setAttribute(
    "aria-label",
    page ? `${word}: ${page.title.toLowerCase()}` : none,
  );
  arrow.setAttribute("aria-disabled", String(!page));
  arrow.querySelector("span").textContent = String(page?.round ?? "");
}

// ---------------------------------------------------------------- the games

/** @param {Game} game @param {Date} now @param {boolean} opening */
function gameRow(game, now, opening) {
  const { middle, label, extra, winner } = rowOf(game, now);
  const next = opening && kindOf(game, now) === "to come";
  const { when } = game;
  const day = (text) => (when ? text(when) : "Date TBC");
  return el(
    "li",
    { class: `fd-fix-row${next ? " is-next" : ""}` },
    el("span", { class: "fd-fix-day", text: day(longDateFmt.format) }),
    // The stylesheet keeps the line break: the weekday goes above the date.
    el("span", {
      class: "fd-fix-day-short",
      text: day((d) => `${weekdayFmt.format(d)}\n${dateFmt.format(d)}`),
    }),
    side(game.home, "home", winner),
    el("span", {
      class: "fd-fix-mid",
      text: middle ?? timeFmt.format(when),
    }),
    side(game.away, "away", winner),
    label ? el("span", { class: "fd-fix-label", text: label }) : null,
    extra ? el("span", { class: "fd-fix-extra", text: extra }) : null,
  );
}

/* A club, full name and code. One from another division has no page to open, so it isn't a button. */
function side(id, where, winner) {
  const button = tableTeamButton(clubs.get(id));
  const node = state.model.teams.has(id)
    ? button
    : el("span", null, [...button.childNodes]);
  node.classList.add("fd-fix-side", `fd-fix-side--${where}`);
  node.classList.toggle("is-winner", id === winner);
  return node;
}

// ---------------------------------------------------------------- the lines under them

function linesAfter(index, now) {
  const facts = state.data.fixtures;
  const { pages, open } = fixtures;
  const page = pages[index];
  const playoffs = page.round === null;
  // The last matchweek, or the play-offs: no matchweek comes after.
  const ending = !pages[index + 1] || pages[index + 1].round === null;
  const also = index === open ? alsoComing(fixtures, now) : [];
  const lines = [
    scoresAreOld(page, now) &&
      "Scores aren't live. This page updates once a night.",
    pages[index + 1]?.round === null &&
      el("button", {
        type: "button",
        class: "fd-fix-jump",
        text: "See the play-offs",
        onclick: seePlayoffs,
      }),
    also.length > 0 && ["Also coming up: ", also.map(alsoGame)],
    canChange(fixtures, index, now) && "Dates and times can change",
    playoffs &&
      !facts.promotes &&
      "These games decide who plays in this league next season",
    playoffs && facts.note,
  ];
  if (ending)
    lines.push(
      ...movesOf(facts, state.model.teams).map((moved) => [
        el("strong", { text: `${moved.label}:` }),
        " ",
        moved.clubs.map(movedClub),
      ]),
      facts.finished &&
        !facts.moves &&
        "Clubs going up and down will show here once next season's fixtures are in",
    );
  return lines.filter(Boolean).map((line) => el("p", null, line));
}

/** @param {Game} game @param {number} i */
function alsoGame(game, i) {
  return [
    i > 0 && "; ",
    teamButton(clubs.get(game.home)),
    " v ",
    teamButton(clubs.get(game.away)),
    `, ${fullDateFmt.format(game.when)}`,
    game.status !== "TBD" && `, ${timeFmt.format(game.when)}`,
    ` (matchweek ${game.round})`,
  ];
}

function movedClub({ team, note }, i) {
  return [i > 0 && ", ", teamButton(team), note ? ` (${note})` : null];
}

// ---------------------------------------------------------------- turning the pages

function turn(index) {
  try {
    show(index);
    part("live").textContent = fixtures.pages[index].title;
  } catch (error) {
    hideFixtures(error);
  }
  settle();
}

function step(by) {
  if (fixtures.pages[shown + by]) turn(shown + by);
}

/* The play-offs come after the last matchweek, whose link this is. */
function seePlayoffs() {
  step(1);
  pick.focus(); // the link has gone
}

part("prev").addEventListener("click", () => {
  step(-1);
});
part("next").addEventListener("click", () => {
  step(1);
});
pick.addEventListener("change", () => {
  turn(fixtures.pages.findIndex((page) => page.key === pick.value));
});
part("jump").addEventListener("click", (event) => {
  // The way back takes this link's place, so the second click of a double click would undo the first.
  if (event.detail > 1) return;
  turn(shown === fixtures.open ? fixtures.results : fixtures.open);
  pick.focus(); // the words just pressed have changed or gone
});
// A page just turned may have put a club under the pointer: a double click mustn't open it too.
card.addEventListener("click", (event) => {
  if (event.detail > 1) event.stopPropagation();
});
