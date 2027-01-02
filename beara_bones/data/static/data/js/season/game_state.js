import { state } from "./state.js";
import { clear, el, pct, shareable, teamButton } from "./dom.js";
import { gameStateOf } from "./model.js";

export function renderGameState() {
  const box = clear(document.getElementById("fd-gamestate"));
  const model = state.model;
  const league = model.leagueGameState;
  shareable("game-state", model.hasHt && league);
  if (!model.hasHt || !league) {
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text: "No half-time scores stored for this season.",
      }),
    );
    return;
  }
  const decided = league.leaderWon + league.leaderDrew + league.leaderLost;
  const goals = league.firstHalfGoals + league.secondHalfGoals;
  const perTeam = model.ids.map((id) => ({ id: id, gs: gameStateOf(id) }));
  const comebacks = perTeam.reduce((s, t) => s + t.gs.behind.W, 0);
  box.appendChild(
    el(
      "ul",
      { class: "fd-gs-stats" },
      gsStat(
        pct(league.leaderWon, decided),
        "of half-time leaders won",
        `${league.leaderDrew} drew, ${league.leaderLost} lost`,
      ),
      gsStat(
        String(comebacks),
        comebacks === 1 ? "comeback win" : "comeback wins",
        "from behind at the break",
      ),
      gsStat(
        pct(league.secondHalfGoals, goals),
        "of goals after the break",
        `${league.secondHalfGoals} of ${goals}`,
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
        (t) => t.gs.pointsWonFromBehind,
        (t) => {
          const b = t.gs.behind;
          return `${b.W}W ${b.D}D in ${b.n} games behind`;
        },
      ),
      gsList(
        "Points dropped from leads",
        perTeam,
        (t) => t.gs.pointsDroppedFromLead,
        (t) => {
          const l = t.gs.lead;
          return `${l.D}D ${l.L}L in ${l.n} games ahead`;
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
  const top = perTeam
    .filter((t) => value(t) > 0)
    .sort((a, b) => value(b) - value(a))
    .slice(0, 5);
  return el(
    "div",
    { class: "fd-gs-list" },
    el("h3", { class: "fd-subhead", text: title }),
    top.length
      ? el(
          "ol",
          { class: "fd-rank" },
          top.map((t) =>
            el(
              "li",
              { class: "fd-rank-row", title: note(t) },
              teamButton(state.model.teams.get(t.id)),
              el("strong", { class: "fd-rank-value", text: value(t) }),
            ),
          ),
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
  const gs = gameStateOf(id);
  if (!gs.games) return el("p", { class: "fd-muted", text: "No games yet." });
  const rows = [
    ["lead", "Ahead at half time"],
    ["level", "Level at half time"],
    ["behind", "Behind at half time"],
  ].map((pair) => {
    const rec = gs[pair[0]];
    return el(
      "li",
      { class: "fd-gs-row" },
      el("span", { class: "fd-gs-row-label", text: pair[1] }),
      wdlBar(rec),
      el("span", {
        class: "fd-gs-row-note",
        text: rec.n ? `${rec.W}W ${rec.D}D ${rec.L}L` : "Never",
      }),
    );
  });
  const g = gs.goals;
  return el(
    "div",
    { class: "fd-gs-team" },
    el("ul", { class: "fd-gs-rows" }, rows),
    el(
      "p",
      { class: "fd-gs-halves" },
      el("span", {
        text: `Scored ${g.for1} before the break, ${g.for2} after`,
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
  const bar = el("span", {
    class: "fd-wdl",
    role: "img",
    "aria-label": `${rec.W} won, ${rec.D} drawn, ${rec.L} lost`,
  });
  ["W", "D", "L"].forEach((r) => {
    if (rec[r])
      bar.appendChild(
        el("span", {
          class: `fd-wdl-${r.toLowerCase()}`,
          style: { flexGrow: rec[r] },
        }),
      );
  });
  if (!rec.n) bar.classList.add("is-empty");
  return bar;
}
