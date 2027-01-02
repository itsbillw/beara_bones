import { state } from "./state.js";
import { clear, dateFmt, el, fmt, shareable, teamButton } from "./dom.js";

/* Each record's label and how its value reads; a match record without a note. */
const RECORDS = {
  biggest_win: ["Biggest win", null],
  goal_fest: ["Goal-fest", (v) => `${v} goals`],
  longest_winning_run: ["Longest winning run", (v) => `${v} wins`],
  longest_unbeaten_run: ["Longest unbeaten run", (v) => `${v} games`],
  form_team: ["Form team", (v) => `${fmt(v)} pts a game, last six`],
  most_goals: ["Most goals", (v) => `${v} scored`],
  meanest_defence: ["Meanest defence", (v) => `${v} conceded`],
  most_clean_sheets: ["Most clean sheets", (v) => `${v} shut-outs`],
  fortress: ["Fortress", (v) => `${fmt(v)} pts a game at home`],
  best_travellers: ["Best travellers", (v) => `${fmt(v)} pts a game away`],
};

export function renderRecords() {
  const model = state.model;
  const list = clear(document.getElementById("fd-records"));
  const any = model.played.length && model.records.length;
  shareable("records", any);
  if (!any) {
    list.appendChild(
      el("li", {
        class: "fd-muted",
        text: "Records appear once games are played.",
      }),
    );
    return;
  }
  model.records.forEach((row) => {
    const spec = RECORDS[row[0]];
    if (!spec) return;
    const note = spec[1] ? spec[1](row[3]) : null;
    list.appendChild(
      row[1] !== null
        ? recordMatch(spec[0], model.matches[row[1]], note)
        : recordTeam(spec[0], row[2], note),
    );
  });
}

function recordTeam(label, id, value) {
  const team = state.model.teams.get(id);
  return el(
    "li",
    { class: "fd-record" },
    el("span", { class: "fd-record-label", text: label }),
    teamButton(team),
    el("span", { class: "fd-record-value", text: value }),
  );
}

function recordMatch(label, m, note) {
  const home = state.model.teams.get(m.home),
    away = state.model.teams.get(m.away);
  return el(
    "li",
    { class: "fd-record fd-record--match" },
    el("span", { class: "fd-record-label", text: label }),
    el(
      "span",
      { class: "fd-record-fixture" },
      teamButton(home, home.short),
      el("strong", { class: "fd-record-score", text: `${m.hg}–${m.ag}` }),
      teamButton(away, away.short),
    ),
    el("span", {
      class: "fd-record-value",
      text: (note ? `${note} · ` : "") + dateFmt.format(m.when),
    }),
  );
}
