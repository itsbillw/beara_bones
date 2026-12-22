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
  var model = state.model;
  var box = clear(document.getElementById("fd-kpis"));
  var games = model.played;
  var goals = games.reduce(function (s, m) {
    return s + m.hg + m.ag;
  }, 0);
  var homeWins = games.filter(function (m) {
    return m.hg > m.ag;
  }).length;
  var draws = games.filter(function (m) {
    return m.hg === m.ag;
  }).length;
  var awayWins = games.length - homeWins - draws;
  var table = currentTable();
  var leader = table[0];
  var finished = !model.upcoming.length && !model.live.length;

  var snap = model.snapshots[lastIndex()];
  box.appendChild(
    kpi(
      finished ? "Season complete" : "Latest",
      finished ? "Full time" : snap.label,
      games.length + " of " + model.matches.length + " games played",
    ),
  );
  box.appendChild(
    kpi(
      "Goals",
      String(goals),
      games.length ? fmt(goals / games.length) + " per game" : "—",
    ),
  );

  var split = el(
    "div",
    { class: "fd-split", "aria-hidden": "true" },
    el("span", { class: "fd-split-home", style: { flexGrow: homeWins } }),
    el("span", { class: "fd-split-draw", style: { flexGrow: draws } }),
    el("span", { class: "fd-split-away", style: { flexGrow: awayWins } }),
  );
  var pct = function (n) {
    return games.length ? Math.round((n / games.length) * 100) + "%" : "—";
  };
  var resultsKpi = kpi(
    "Results",
    pct(homeWins) + " home wins",
    pct(draws) + " draws · " + pct(awayWins) + " away wins",
  );
  resultsKpi.appendChild(split);
  box.appendChild(resultsKpi);

  if (leader && leader.p) {
    var lead = table[1] ? leader.pts - table[1].pts : 0;
    var leaderTeam = model.teams.get(leader.id);
    var leaderKpi = kpi(
      finished ? "Champions" : "Top of the table",
      "",
      leader.pts +
        " pts" +
        (lead ? " · " + lead + " clear" : " · level on points"),
    );
    leaderKpi
      .querySelector(".fd-kpi-value")
      .appendChild(teamButton(leaderTeam));
    box.appendChild(leaderKpi);
  }

  var next = model.upcoming.find(function (m) {
    return m.when;
  });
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
    { class: "fd-kpi" + (variant ? " fd-kpi--" + variant : "") },
    el("span", { class: "fd-kpi-label", text: label }),
    el("span", { class: "fd-kpi-value", text: value }),
    note ? el("span", { class: "fd-kpi-note", text: note }) : null,
  );
}
