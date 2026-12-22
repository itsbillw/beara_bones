import { state } from "./state.js";
import {
  clear,
  el,
  fmt,
  longDateFmt,
  relativeDays,
  teamButton,
} from "./dom.js";
import { currentTable, lastIndex } from "./model.js";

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

  const snap = model.snapshots[lastIndex()];
  box.appendChild(
    kpi(
      finished ? "Season complete" : "Latest",
      finished ? "Full time" : snap.label,
      `${games.length} of ${model.matches.length} games played`,
    ),
  );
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
    const leaderKpi = kpi(
      finished ? "Champions" : "Top of the table",
      "",
      `${leader.pts} pts · ${lead ? `${lead} clear` : "level on points"}`,
    );
    leaderKpi
      .querySelector(".fd-kpi-value")
      .appendChild(teamButton(leaderTeam));
    box.appendChild(leaderKpi);
  }

  const next = model.upcoming.find((m) => m.when);
  if (model.live.length) {
    box.appendChild(
      kpi(
        "Live now",
        model.live.length + (model.live.length === 1 ? " game" : " games"),
        "Scores update with the pipeline",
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

function kpi(label, value, note, variant) {
  return el(
    "li",
    { class: `fd-kpi${variant ? ` fd-kpi--${variant}` : ""}` },
    el("span", { class: "fd-kpi-label", text: label }),
    el("span", { class: "fd-kpi-value", text: value }),
    note ? el("span", { class: "fd-kpi-note", text: note }) : null,
  );
}
