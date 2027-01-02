import { on } from "./events.js";
import { state } from "./state.js";
import {
  REDUCED_MOTION,
  clear,
  crest,
  currentView,
  dateFmt,
  el,
  fmt,
  longDateFmt,
  opponentOf,
  ordinal,
  pathFor,
  points,
  relativeDays,
  root,
  settle,
  signed,
  svg,
  timeFmt,
  yearDateFmt,
} from "./dom.js";
import { currentTable, lastIndex, teamSeason } from "./model.js";
import { applyRaceHighlight } from "./race.js";
import { setView } from "./tabs.js";
import { halfTimePanel } from "./game_state.js";
import { renderTeamElo } from "./elo.js";
import { renderTeamProjection } from "./projection.js";
import { deductionText, takenOff } from "./table_model.js";

export function renderTeamPicker() {
  const select = clear(document.getElementById("fd-team-select"));
  Array.from(state.model.teams.values())
    .sort((a, b) => a.name.localeCompare(b.name))
    .forEach((t) => {
      select.appendChild(el("option", { value: t.id, text: t.name }));
    });
  if (state.team !== null) select.value = String(state.team);
}

/* Show a club. `open`: go to its name on the Team tab too, from `link` if one was pressed. */
export function selectTeam(id, open, link) {
  if (!state.model.teams.has(id)) return;
  state.team = id;
  state.picked = true;
  state.h2hOpponent = null;
  /** @type {HTMLSelectElement} */ (
    document.getElementById("fd-team-select")
  ).value = String(id);
  renderTeam();
  updateTeamTab();
  applyRaceHighlight();
  document.querySelectorAll("#fd-table tbody tr").forEach((tr) => {
    tr.classList.toggle("is-selected", Number(tr.dataset.team) === id);
  });
  const url = new URL(window.location.href);
  url.searchParams.set("team", id);
  history.replaceState(null, "", url);
  settle();
  if (open) {
    // A team picked anywhere in the Overview opens it on the Team tab.
    const switching = currentView() !== "team";
    if (switching) {
      setView("team");
      const card = link?.closest("section, .fd-kpis");
      state.opened = link && { link, card, id, data: state.data };
    }
    document.querySelector(".fd-tabs").scrollIntoView({
      behavior: REDUCED_MOTION || switching ? "auto" : "smooth",
      block: "start",
    });
    /** @type {HTMLElement} */ (document.querySelector(".fd-team-name")).focus({
      preventScroll: true,
    });
  }
}

/* The keyboard goes back to the link that opened the club, or to the club's link in the same card if that
   was redrawn. After a change of season, or on the way past another club, it stays where it is. */
function returnToLink() {
  const { link, card, id, data } = state.opened ?? {};
  if (!link || data !== state.data || id !== state.team) return;
  const again = link.isConnected
    ? link
    : card.querySelector(`.fd-team-link[data-team="${id}"]`);
  again?.focus();
}

export function updateTeamTab() {
  const team = state.model?.teams.get(state.team);
  const show = team && (state.picked || state.teamSeen);
  document.getElementById("fd-tab-team-name").textContent = show
    ? team.name
    : "";
}

document
  .getElementById("fd-team-select")
  .addEventListener("change", (event) => {
    selectTeam(
      Number(/** @type {HTMLSelectElement} */ (event.target).value),
      false,
    );
  });

root.addEventListener("click", (event) => {
  const link = /** @type {HTMLInputElement} */ (event.target).closest(
    ".fd-team-link, [data-pick-team]",
  );
  if (!link || !root.contains(link)) return;
  selectTeam(Number(link.dataset.team || link.dataset.pickTeam), true, link);
});

function difficulty(opponentId) {
  // 5 = hardest. Based on the opponent's current league position.
  const model = state.model;
  const pos =
    model.series[opponentId].pos[lastIndex()] ||
    Math.ceil(model.ids.length / 2);
  const n = model.ids.length || 20;
  return 5 - Math.min(4, Math.floor(((pos - 1) / n) * 5));
}

/* "On pace for 74 pts, after 4 taken off", from all the games it has; "" once none are left, or the
   season is final without them. */
function paceText(id, ppg) {
  const games = state.model.matches.filter(
    (m) => (m.home === id || m.away === id) && m.state !== "cancelled",
  );
  if (state.data.table_facts?.final || games.every((m) => m.state === "played"))
    return "";
  const off = takenOff(state.data.table_facts, id, lastIndex());
  const total = Math.round(ppg * games.length) - off;
  return `On pace for ${points(total)} pts${off > 0 ? `, after ${off} taken off` : ""}`;
}

export function renderTeam() {
  const body = clear(document.getElementById("fd-team-body"));
  const model = state.model;
  if (state.team === null || !model.teams.has(state.team)) {
    body.appendChild(
      el("p", { class: "fd-muted", text: "Pick a team to see its season." }),
    );
    return;
  }
  const id = state.team;
  const team = model.teams.get(id);
  const stats = teamSeason(id);
  const table = currentTable();
  const row = table.find((r) => r.id === id);
  const taken = deductionText(state.data.table_facts, id, lastIndex());
  root.style.setProperty("--team-color", team.color);

  const hero = el(
    "div",
    { class: "fd-team-hero" },
    el("div", { class: "fd-team-crest" }, crest(team, 84)),
    el(
      "div",
      { class: "fd-team-id" },
      el("h3", { class: "fd-team-name", tabindex: -1, text: team.name }),
      el(
        "p",
        { class: "fd-team-line" },
        el("span", {
          class: "fd-team-pos",
          text: row.p ? ordinal(row.pos) : "—",
        }),
        el("span", {
          text:
            points(row.pts) +
            " pts · " +
            row.w +
            "W " +
            row.d +
            "D " +
            row.l +
            "L · GD " +
            signed(row.gd),
        }),
      ),
      taken ? el("p", { class: "fd-muted", text: taken }) : null,
      stats.streak
        ? el("span", {
            class: `fd-streak fd-streak--${stats.streak.tone}`,
            text: stats.streak.text,
          })
        : null,
    ),
  );
  body.appendChild(hero);

  const tiles = el(
    "ul",
    { class: "fd-team-tiles" },
    statTile(
      "Points per game",
      fmt(stats.ppg),
      row.p ? paceText(id, stats.ppg) : "",
    ),
    statTile(
      "Home",
      fmt(stats.homePpg),
      `${stats.homeGames} games · ppg`,
      splitBar(stats.homePpg),
    ),
    statTile(
      "Away",
      fmt(stats.awayPpg),
      `${stats.awayGames} games · ppg`,
      splitBar(stats.awayPpg),
    ),
    statTile(
      "Goals",
      `${row.gf} : ${row.ga}`,
      row.p
        ? fmt(row.gf / row.p) +
            " scored, " +
            fmt(row.ga / row.p) +
            " conceded per game"
        : "",
    ),
    statTile(
      "Clean sheets",
      String(stats.cleanSheets),
      `${stats.failedToScore} games without scoring`,
    ),
  );
  body.appendChild(tiles);

  body.appendChild(
    el(
      "div",
      { class: "fd-team-insights" },
      el(
        "div",
        { class: "fd-team-insight" },
        chartHead("finish", "Projected finish"),
        el("div", { id: "fd-team-proj" }),
      ),
      el(
        "div",
        { class: "fd-team-insight" },
        el("h4", { class: "fd-subhead", text: "Game state" }),
        halfTimePanel(id),
      ),
    ),
  );
  renderTeamProjection();

  const cols = el("div", { class: "fd-team-cols" });
  const left = el("div", { class: "fd-team-col fd-team-col--fill" });
  left.appendChild(chartHead("position", "League position"));
  left.appendChild(positionSparkline(id));
  left.appendChild(el("h4", { class: "fd-subhead", text: "Last ten" }));
  left.appendChild(formTiles(stats.results.slice(-10), id));
  left.appendChild(el("h4", { class: "fd-subhead", text: "All results" }));
  left.appendChild(resultsList(stats.results.slice().reverse(), id));
  cols.appendChild(left);

  const right = el("div", { class: "fd-team-col" });
  right.appendChild(el("h4", { class: "fd-subhead", text: "Coming up" }));
  right.appendChild(fixtureList(stats.upcoming.slice(0, 6), id));
  right.appendChild(el("h4", { class: "fd-subhead", text: "Head to head" }));
  right.appendChild(h2hPanel(id, stats));
  cols.appendChild(right);
  body.appendChild(cols);

  body.appendChild(
    el(
      "div",
      { class: "fd-team-elo" },
      chartHead("rating", "Elo rating, every stored season"),
      el("div", { id: "fd-team-elo" }),
    ),
  );
  renderTeamElo();
}

/* With a Share button like the card's own. */
function chartHead(card, text) {
  const button = /** @type {HTMLElement} */ (
    root.querySelector(".fd-share:not([aria-busy])").cloneNode(true)
  );
  button.dataset.share = card;
  button.setAttribute("aria-label", `Share ${text}`);
  return el(
    "div",
    { class: "fd-subhead-row" },
    el("h4", { class: "fd-subhead", "data-card": card, text }),
    button,
  );
}

function statTile(label, value, note, extra) {
  return el(
    "li",
    { class: "fd-tile" },
    el("span", { class: "fd-tile-label", text: label }),
    el("span", { class: "fd-tile-value", text: value }),
    extra || null,
    note ? el("span", { class: "fd-tile-note", text: note }) : null,
  );
}

function splitBar(ppg) {
  return el(
    "span",
    { class: "fd-meter", "aria-hidden": "true" },
    el("span", { style: { width: `${Math.min(ppg / 3, 1) * 100}%` } }),
  );
}

function positionSparkline(id) {
  const model = state.model;
  const pos = model.series[id].pos.slice(1);
  const n = model.ids.length;
  const width = 560,
    height = 150,
    pad = { l: 26, r: 12, t: 10, b: 18 };
  const innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  const maxK = Math.max(model.rounds, pos.length, 2);
  const x = (k) => pad.l + ((k - 1) / (maxK - 1)) * innerW;
  const y = (p) => pad.t + ((p - 1) / Math.max(n - 1, 1)) * innerH;
  const s = svg("svg", {
    class: "fd-spark",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": `${model.teams.get(id).name} league position by matchweek`,
  });
  const band = innerH / Math.max(n - 1, 1);
  model.zones.forEach((z) => {
    if (z.from > n) return; // a zone past the bottom of a small table
    s.appendChild(
      svg("rect", {
        class: `fd-band fd-band--${z.kind}`,
        x: pad.l,
        width: innerW,
        y: Math.max(y(z.from) - band / 2, pad.t),
        height:
          Math.min(y(z.to) + band / 2, pad.t + innerH) -
          Math.max(y(z.from) - band / 2, pad.t),
      }),
    );
  });
  [1, Math.ceil(n / 2), n].forEach((p) => {
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: pad.l - 6,
        y: y(p) + 4,
        "text-anchor": "end",
        text: p,
      }),
    );
  });
  if (!pos.length) return s;
  const pts = pos.map((p, i) => [x(i + 1), y(p)]);
  const area =
    pathFor(pts, true) +
    "L" +
    pts[pts.length - 1][0] +
    "," +
    (pad.t + innerH) +
    "L" +
    pts[0][0] +
    "," +
    (pad.t + innerH) +
    "Z";
  s.appendChild(svg("path", { class: "fd-spark-area", d: area }));
  s.appendChild(svg("path", { class: "fd-spark-line", d: pathFor(pts, true) }));
  pts.forEach((p, i) => {
    const dot = svg(
      "circle",
      {
        class: "fd-spark-dot",
        cx: p[0],
        cy: p[1],
        r: i === pts.length - 1 ? 4.5 : 2.5,
      },
      svg("title", {
        text: `${model.snapshots[i + 1].label}: ${ordinal(pos[i])}`,
      }),
    );
    s.appendChild(dot);
  });
  const best = Math.min.apply(null, pos),
    worst = Math.max.apply(null, pos);
  s.appendChild(
    svg("text", {
      class: "fd-axis-label",
      x: width - pad.r,
      y: height - 2,
      "text-anchor": "end",
      text: `High ${ordinal(best)} · Low ${ordinal(worst)}`,
    }),
  );
  return s;
}

function formTiles(results, id) {
  if (!results.length)
    return el("p", { class: "fd-muted", text: "No games yet." });
  return el(
    "ol",
    { class: "fd-form-tiles" },
    results.map((r) => {
      const opp = opponentOf(r.match, id);
      return el(
        "li",
        {
          class: `fd-form-tile fd-form-tile--${r.r.toLowerCase()}`,
          title:
            (r.home ? "vs " : "at ") +
            opp.name +
            " · " +
            longDateFmt.format(r.match.when),
        },
        el("span", { class: "fd-form-letter", text: r.r }),
        crest(opp, 22),
        el("span", { class: "fd-form-score", text: `${r.gf}–${r.ga}` }),
        el("span", { class: "fd-form-ha", text: r.home ? "H" : "A" }),
      );
    }),
  );
}

function resultsList(results, id) {
  if (!results.length)
    return el("p", { class: "fd-muted", text: "No results yet." });
  return el(
    "ul",
    { class: "fd-list fd-list--scroll fd-list--fill" },
    results.map((r) => {
      const opp = opponentOf(r.match, id);
      return el(
        "li",
        {
          class: `fd-list-row fd-list-row--h2h fd-list-row--${r.r.toLowerCase()}`,
          "data-row-h2h": opp.id,
          title: `Head to head with ${opp.name}`,
        },
        el("span", {
          class: "fd-list-date",
          text: dateFmt.format(r.match.when),
        }),
        el("span", {
          class: `fd-pill fd-pill--${r.r.toLowerCase()}`,
          text: r.r,
        }),
        el("span", { class: "fd-list-ha", text: r.home ? "H" : "A" }),
        el(
          "button",
          {
            type: "button",
            class: "fd-team-link fd-list-team",
            "data-team": opp.id,
            title: `View ${opp.name}`,
          },
          crest(opp, 20),
          el("span", { text: opp.name }),
        ),
        el("strong", { class: "fd-list-score", text: `${r.gf}–${r.ga}` }),
        h2hChip(opp),
      );
    }),
  );
}

function fixtureList(fixtures, id) {
  if (!fixtures.length)
    return el("p", {
      class: "fd-muted",
      text: "No fixtures left this season.",
    });
  return el(
    "ul",
    { class: "fd-list" },
    fixtures.map((m) => {
      const opp = opponentOf(m, id);
      const diff = difficulty(opp.id);
      return el(
        "li",
        {
          class: "fd-list-row fd-list-row--h2h",
          "data-row-h2h": opp.id,
          title: `Head to head with ${opp.name}`,
        },
        el(
          "span",
          { class: "fd-list-date" },
          el("strong", { text: m.when ? relativeDays(m.when) : "TBC" }),
          m.when
            ? el("small", {
                text: `${longDateFmt.format(m.when)} · ${timeFmt.format(m.when)}`,
              })
            : null,
        ),
        el("span", { class: "fd-list-ha", text: m.home === id ? "H" : "A" }),
        el(
          "button",
          {
            type: "button",
            class: "fd-team-link fd-list-team",
            "data-team": opp.id,
            title: `View ${opp.name}`,
          },
          crest(opp, 20),
          el("span", { text: opp.name }),
        ),
        el("span", {
          class: `fd-fdr fd-fdr--${diff}`,
          title: `Difficulty ${diff} of 5 (opponent's league position)`,
          text: diff,
        }),
        h2hChip(opp),
      );
    }),
  );
}

function h2hChip(opp) {
  return el("button", {
    type: "button",
    class: "fd-mini-btn",
    "data-h2h": opp.id,
    "aria-pressed": String(opp.id === state.h2hOpponent),
    "aria-label": `H2H: head to head with ${opp.name}`,
    text: "H2H",
  });
}

// A row in the results or fixtures lists opens head to head with that
// opponent; the team name inside it (a .fd-team-link) opens the spotlight
// instead. The row is a mouse shortcut: its H2H chip is the keyboard route.
root.addEventListener("click", (event) => {
  const target = /** @type {Element} */ (event.target);
  if (target.closest(".fd-team-link")) return;
  const btn = target.closest("[data-h2h], [data-row-h2h]");
  if (!btn || !root.contains(btn)) return;
  if (btn.matches("[data-row-h2h]") && hasSelection()) return;
  state.h2hOpponent = Number(btn.dataset.h2h || btn.dataset.rowH2h);
  state.h2hPicked = true;
  const select = /** @type {HTMLSelectElement} */ (
    document.getElementById("fd-h2h-select")
  );
  if (select) {
    select.value = String(state.h2hOpponent);
    loadH2h();
    select.closest(".fd-h2h").scrollIntoView({
      behavior: REDUCED_MOTION ? "auto" : "smooth",
      block: "nearest",
    });
    settle();
  }
});

function h2hPanel(id, stats) {
  const model = state.model;
  if (!model.teams.has(state.h2hOpponent)) {
    const next = stats.upcoming[0];
    state.h2hPicked = false;
    state.h2hOpponent = next
      ? next.home === id
        ? next.away
        : next.home
      : model.ids.find((x) => x !== id);
  }
  const select = /** @type {HTMLSelectElement} */ (
    el("select", { id: "fd-h2h-select", "aria-label": "Opponent" })
  );
  Array.from(model.teams.values())
    .filter((t) => t.id !== id)
    .sort((a, b) => a.name.localeCompare(b.name))
    .forEach((t) => {
      select.appendChild(el("option", { value: t.id, text: t.name }));
    });
  select.value = String(state.h2hOpponent);
  select.addEventListener("change", () => {
    state.h2hOpponent = Number(select.value);
    state.h2hPicked = true;
    loadH2h();
    settle();
  });
  const wrap = el(
    "div",
    { class: "fd-h2h" },
    el(
      "label",
      { class: "fd-select fd-select--inline" },
      el("span", { text: "Against" }),
      select,
    ),
    el("div", {
      id: "fd-h2h-body",
      class: "fd-h2h-body",
      "aria-live": "polite",
    }),
  );
  // Once the box is on the page.
  state.coming.push(
    new Promise((done) => {
      setTimeout(() => done(loadH2h()), 0);
    }),
  );
  return wrap;
}

let h2hRequest = 0;

function hasSelection() {
  const sel = window.getSelection?.();
  return Boolean(sel && !sel.isCollapsed && sel.toString().trim());
}

function markH2hRows() {
  root.querySelectorAll("[data-row-h2h]").forEach((row) => {
    const on = Number(row.dataset.rowH2h) === state.h2hOpponent;
    row.classList.toggle("is-h2h", on);
    const chip = row.querySelector("[data-h2h]");
    if (chip) chip.setAttribute("aria-pressed", String(on));
  });
}

function loadH2h() {
  const body = document.getElementById("fd-h2h-body");
  if (!body || state.team === null || state.h2hOpponent === null) return;
  markH2hRows();
  const a = state.team,
    b = state.h2hOpponent;
  const ticket = ++h2hRequest;
  body.classList.add("is-loading");
  const url =
    state.data.h2h_url +
    "?a=" +
    encodeURIComponent(a) +
    "&b=" +
    encodeURIComponent(b);
  return fetch(url, { headers: { Accept: "application/json" } })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((data) => {
      if (ticket !== h2hRequest) return;
      renderH2h(body, data);
    })
    .catch(() => {
      if (ticket !== h2hRequest) return;
      clear(body).appendChild(
        el("p", {
          class: "fd-muted",
          text: "Couldn't load the head-to-head just now.",
        }),
      );
    })
    .finally(() => {
      body.classList.remove("is-loading");
    });
}

function renderH2h(body, data) {
  clear(body);
  const model = state.model;
  const ta = model.teams.get(data.team_a),
    tb = model.teams.get(data.team_b);
  if (!data.played) {
    body.appendChild(
      el("p", {
        class: "fd-muted",
        text: "No meetings on record between these two yet.",
      }),
    );
    return;
  }
  const bar = el(
    "div",
    { class: "fd-h2h-bar", "aria-hidden": "true" },
    el("span", {
      class: "fd-h2h-a",
      style: { flexGrow: data.a_wins, background: ta.color },
    }),
    el("span", { class: "fd-h2h-d", style: { flexGrow: data.draws } }),
    el("span", {
      class: "fd-h2h-b",
      style: { flexGrow: data.b_wins, background: tb.color },
    }),
  );
  body.appendChild(
    el(
      "div",
      { class: "fd-h2h-summary" },
      el(
        "div",
        { class: "fd-h2h-side" },
        crest(ta, 36),
        el("strong", { text: data.a_wins }),
        el("small", { text: "wins" }),
      ),
      el(
        "div",
        { class: "fd-h2h-side" },
        el("strong", { text: data.draws }),
        el("small", { text: data.draws === 1 ? "draw" : "draws" }),
      ),
      el(
        "div",
        { class: "fd-h2h-side" },
        crest(tb, 36),
        el("strong", { text: data.b_wins }),
        el("small", { text: "wins" }),
      ),
    ),
  );
  body.appendChild(bar);
  body.appendChild(
    el("p", {
      class: "fd-h2h-note",
      text:
        data.played +
        (data.played === 1 ? " meeting" : " meetings") +
        " on record · goals " +
        data.a_goals +
        "–" +
        data.b_goals,
    }),
  );
  body.appendChild(
    el(
      "ul",
      { class: "fd-list" },
      data.meetings.slice(0, 8).map((m) => {
        const tone = m.winner === "draw" ? "d" : m.winner === "a" ? "w" : "l";
        return el(
          "li",
          { class: `fd-list-row fd-list-row--${tone}` },
          el("span", {
            class: "fd-list-date",
            text: m.date ? yearDateFmt.format(new Date(m.date)) : m.season,
          }),
          el(
            "span",
            { class: "fd-h2h-fixture" },
            el("span", { text: m.home }),
            el("strong", { class: "fd-list-score", text: `${m.hg}–${m.ag}` }),
            el("span", { text: m.away }),
          ),
        );
      }),
    ),
  );
}

on("team:pick", selectTeam);
on("team:shown", updateTeamTab);
on("overview:back", returnToLink);
