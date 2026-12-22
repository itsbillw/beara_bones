import { state } from "./state.js";
import { clear, dateFmt, el, fmt, teamButton } from "./dom.js";

/* Each record's label and how its value reads; a match record without a note. */
var RECORDS = {
  biggest_win: ["Biggest win", null],
  goal_fest: [
    "Goal-fest",
    function (v) {
      return v + " goals";
    },
  ],
  longest_winning_run: [
    "Longest winning run",
    function (v) {
      return v + " wins";
    },
  ],
  longest_unbeaten_run: [
    "Longest unbeaten run",
    function (v) {
      return v + " games";
    },
  ],
  form_team: [
    "Form team",
    function (v) {
      return fmt(v) + " pts a game, last six";
    },
  ],
  most_goals: [
    "Most goals",
    function (v) {
      return v + " scored";
    },
  ],
  meanest_defence: [
    "Meanest defence",
    function (v) {
      return v + " conceded";
    },
  ],
  most_clean_sheets: [
    "Most clean sheets",
    function (v) {
      return v + " shut-outs";
    },
  ],
  fortress: [
    "Fortress",
    function (v) {
      return fmt(v) + " pts a game at home";
    },
  ],
  best_travellers: [
    "Best travellers",
    function (v) {
      return fmt(v) + " pts a game away";
    },
  ],
};

export function renderRecords() {
  var model = state.model;
  var list = clear(document.getElementById("fd-records"));
  if (!model.played.length || !model.records.length) {
    list.appendChild(
      el("li", {
        class: "fd-muted",
        text: "Records appear once games are played.",
      }),
    );
    return;
  }
  model.records.forEach(function (row) {
    var spec = RECORDS[row[0]];
    if (!spec) return;
    var note = spec[1] ? spec[1](row[3]) : null;
    list.appendChild(
      row[1] !== null
        ? recordMatch(spec[0], model.matches[row[1]], note)
        : recordTeam(spec[0], row[2], note),
    );
  });
}

function recordTeam(label, id, value) {
  var team = state.model.teams.get(id);
  return el(
    "li",
    { class: "fd-record" },
    el("span", { class: "fd-record-label", text: label }),
    teamButton(team),
    el("span", { class: "fd-record-value", text: value }),
  );
}

function recordMatch(label, m, note) {
  var home = state.model.teams.get(m.home),
    away = state.model.teams.get(m.away);
  return el(
    "li",
    { class: "fd-record fd-record--match" },
    el("span", { class: "fd-record-label", text: label }),
    el(
      "span",
      { class: "fd-record-fixture" },
      teamButton(home, home.short),
      el("strong", { class: "fd-record-score", text: m.hg + "–" + m.ag }),
      teamButton(away, away.short),
    ),
    el("span", {
      class: "fd-record-value",
      text: (note ? note + " · " : "") + dateFmt.format(m.when),
    }),
  );
}
