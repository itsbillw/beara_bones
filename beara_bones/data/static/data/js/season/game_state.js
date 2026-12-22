import { state } from "./state.js";
import { clear, el, pct, teamButton } from "./dom.js";
import { gameStateOf } from "./model.js";

export function renderGameState() {
  var box = clear(document.getElementById("fd-gamestate"));
  var model = state.model;
  var league = model.leagueGameState;
  if (!model.hasHt || !league) {
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text: "No half-time scores stored for this season.",
      }),
    );
    return;
  }
  var decided = league.leaderWon + league.leaderDrew + league.leaderLost;
  var goals = league.firstHalfGoals + league.secondHalfGoals;
  var perTeam = model.ids.map(function (id) {
    return { id: id, gs: gameStateOf(id) };
  });
  var comebacks = perTeam.reduce(function (s, t) {
    return s + t.gs.behind.W;
  }, 0);
  box.appendChild(
    el(
      "ul",
      { class: "fd-gs-stats" },
      gsStat(
        pct(league.leaderWon, decided),
        "of half-time leaders won",
        league.leaderDrew + " drew, " + league.leaderLost + " lost",
      ),
      gsStat(
        String(comebacks),
        comebacks === 1 ? "comeback win" : "comeback wins",
        "from behind at the break",
      ),
      gsStat(
        pct(league.secondHalfGoals, goals),
        "of goals after the break",
        league.secondHalfGoals + " of " + goals,
      ),
    ),
  );
  box.appendChild(
    el(
      "div",
      { class: "fd-gs-lists" },
      gsList(
        "Points won from behind",
        perTeam,
        function (t) {
          return t.gs.pointsWonFromBehind;
        },
        function (t) {
          var b = t.gs.behind;
          return b.W + "W " + b.D + "D in " + b.n + " games behind";
        },
      ),
      gsList(
        "Points dropped from leads",
        perTeam,
        function (t) {
          return t.gs.pointsDroppedFromLead;
        },
        function (t) {
          var l = t.gs.lead;
          return l.D + "D " + l.L + "L in " + l.n + " games ahead";
        },
      ),
    ),
  );
}

function gsStat(value, label, note) {
  return el(
    "li",
    { class: "fd-gs-stat" },
    el("strong", { class: "fd-gs-value", text: value }),
    el("span", { class: "fd-gs-label", text: label }),
    el("span", { class: "fd-gs-note", text: note }),
  );
}

function gsList(title, perTeam, value, note) {
  var top = perTeam
    .filter(function (t) {
      return value(t) > 0;
    })
    .sort(function (a, b) {
      return value(b) - value(a);
    })
    .slice(0, 5);
  return el(
    "div",
    { class: "fd-gs-list" },
    el("h3", { class: "fd-subhead", text: title }),
    top.length
      ? el(
          "ol",
          { class: "fd-rank" },
          top.map(function (t) {
            return el(
              "li",
              { class: "fd-rank-row", title: note(t) },
              teamButton(state.model.teams.get(t.id)),
              el("strong", { class: "fd-rank-value", text: value(t) }),
            );
          }),
        )
      : el("p", { class: "fd-muted", text: "None yet." }),
  );
}

/* Team tab: W/D/L after leading, level and behind at half time, and goals by half. */
export function halfTimePanel(id) {
  if (!state.model.hasHt)
    return el("p", {
      class: "fd-muted",
      text: "No half-time scores stored for this season.",
    });
  var gs = gameStateOf(id);
  if (!gs.games) return el("p", { class: "fd-muted", text: "No games yet." });
  var rows = [
    ["lead", "Ahead at half time"],
    ["level", "Level at half time"],
    ["behind", "Behind at half time"],
  ].map(function (pair) {
    var rec = gs[pair[0]];
    return el(
      "li",
      { class: "fd-gs-row" },
      el("span", { class: "fd-gs-row-label", text: pair[1] }),
      wdlBar(rec),
      el("span", {
        class: "fd-gs-row-note",
        text: rec.n ? rec.W + "W " + rec.D + "D " + rec.L + "L" : "Never",
      }),
    );
  });
  var g = gs.goals;
  return el(
    "div",
    { class: "fd-gs-team" },
    el("ul", { class: "fd-gs-rows" }, rows),
    el(
      "p",
      { class: "fd-gs-halves" },
      el("span", {
        text: "Scored " + g.for1 + " before the break, " + g.for2 + " after",
      }),
      el("span", {
        text:
          "Conceded " +
          g.against1 +
          " before the break, " +
          g.against2 +
          " after",
      }),
    ),
  );
}

function wdlBar(rec) {
  var bar = el("span", {
    class: "fd-wdl",
    role: "img",
    "aria-label": rec.W + " won, " + rec.D + " drawn, " + rec.L + " lost",
  });
  ["W", "D", "L"].forEach(function (r) {
    if (rec[r])
      bar.appendChild(
        el("span", {
          class: "fd-wdl-" + r.toLowerCase(),
          style: { flexGrow: rec[r] },
        }),
      );
  });
  if (!rec.n) bar.classList.add("is-empty");
  return bar;
}
