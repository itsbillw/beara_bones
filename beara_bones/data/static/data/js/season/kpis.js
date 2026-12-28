import { state } from "./state.js";
import {
  clear,
  el,
  fmt,
  longDateFmt,
  points,
  relativeDays,
  teamButton,
} from "./dom.js";
import { currentTable, lastIndex } from "./model.js";
import { kindOf } from "./fixtures_model.js";

/* The games being played at the last update; a suspended or interrupted one is not. */
export function inPlay(model) {
  const now = new Date();
  return model.live.filter((m) => kindOf(m, now) === "in play");
}

export function renderKpis() {
  const model = state.model;
  const box = clear(document.getElementById("fd-kpis"));
  const games = model.played;
  const goals = games.reduce((s, m) => s + m.hg + m.ag, 0);
  const homeWins = games.filter((m) => m.hg > m.ag).length;
  const draws = games.filter((m) => m.hg === m.ag).length;
  const awayWins = games.length - homeWins - draws;
  const table = currentTable();
  const leader = table[0];
  const finished = !model.upcoming.length && !model.live.length;
  // With the fixtures card on show, the tiles must not contradict it.
  const card = document.getElementById("fd-fixtures").hidden
    ? null
    : state.data.fixtures;

  box.appendChild(latestKpi(card, finished));
  box.appendChild(
    kpi(
      "Goals",
      String(goals),
      games.length ? `${fmt(goals / games.length)} per game` : "—",
    ),
  );

  const split = el(
    "div",
    { class: "fd-split", "aria-hidden": "true" },
    el("span", { class: "fd-split-home", style: { flexGrow: homeWins } }),
    el("span", { class: "fd-split-draw", style: { flexGrow: draws } }),
    el("span", { class: "fd-split-away", style: { flexGrow: awayWins } }),
  );
  const pct = (n) =>
    games.length ? `${Math.round((n / games.length) * 100)}%` : "—";
  const resultsKpi = kpi(
    "Results",
    `${pct(homeWins)} home wins`,
    `${pct(draws)} draws · ${pct(awayWins)} away wins`,
  );
  resultsKpi.appendChild(split);
  box.appendChild(resultsKpi);

  if (leader?.p) {
    const lead = table[1] ? leader.pts - table[1].pts : 0;
    const leaderTeam = model.teams.get(leader.id);
    // The C comes only once the season is final. Level at the top, a league may crown the other club, so then
    // neither has it.
    const facts = state.data.table_facts;
    const champion = facts
      ? facts.final && facts.letters[leader.id]?.includes("C")
      : finished;
    const leaderKpi = kpi(
      champion ? "Champions" : "Top of the table",
      "",
      `${points(leader.pts)} pts · ${lead ? `${lead} clear` : "level on points"}`,
    );
    leaderKpi
      .querySelector(".fd-kpi-value")
      .appendChild(teamButton(leaderTeam));
    box.appendChild(leaderKpi);
  }

  const now = new Date();
  const dated = model.upcoming.filter((m) => m.when);
  // The card tells a game still to come from one postponed, or waiting for its result.
  const next =
    (card && dated.find((m) => kindOf(m, now) === "to come")) || dated[0];
  const playing = inPlay(model).length;
  if (playing) {
    box.appendChild(
      kpi(
        card ? "In play at the last update" : "Live now",
        playing + (playing === 1 ? " game" : " games"),
        "Scores update once a night",
        "live",
      ),
    );
  } else if (next) {
    box.appendChild(
      kpi(
        "Next up",
        relativeDays(next.when),
        model.teams.get(next.home).short +
          " v " +
          model.teams.get(next.away).short +
          " · " +
          longDateFmt.format(next.when),
      ),
    );
  }
}

/* The first tile: how far the season has got. With the card on show, it jumps there. */
function latestKpi(card, finished) {
  const model = state.model;
  // The league games can be over with play-offs still to be settled.
  const playoffsLeft = card?.playoffs.some(
    (g) => g.state === "upcoming" || g.state === "live",
  );
  let label = "Latest";
  // The card's last matchweek: a game played early doesn't move it on.
  let value = card?.results
    ? `Matchweek ${card.results}`
    : model.snapshots[lastIndex()].label;
  if (finished) {
    label = playoffsLeft ? "League games complete" : "Season complete";
    value = "Full time";
  }
  const tile = kpi(
    label,
    value,
    `${model.played.length} of ${model.matches.length} games played`,
  );
  if (card)
    tile
      .querySelector(".fd-kpi-value")
      .replaceChildren(
        el("a", { class: "fd-kpi-jump", href: "#fd-fixtures", text: value }),
      );
  return tile;
}

function kpi(label, value, note, variant) {
  return el(
    "li",
    { class: `fd-kpi${variant ? ` fd-kpi--${variant}` : ""}` },
    el("span", { class: "fd-kpi-label", text: label }),
    el("span", { class: "fd-kpi-value", text: value }),
    note ? el("span", { class: "fd-kpi-note", text: note }) : null,
  );
}
