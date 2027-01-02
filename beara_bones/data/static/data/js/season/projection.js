import { state } from "./state.js";
import {
  append,
  clear,
  el,
  fmt,
  ordinal,
  points,
  shareable,
  svg,
} from "./dom.js";
import { currentTable, lastIndex } from "./model.js";
import { tableTeamButton } from "./table.js";
import { deductionText } from "./table_model.js";
import { eloForSeason } from "./elo.js";
import * as Models from "./goals_model.js";

const SIM_RUNS = 5000;

export function scheduleProjection(eloReady) {
  const model = state.model;
  const sub = document.getElementById("fd-proj-sub");
  const box = clear(document.getElementById("fd-proj"));
  const early = model.played.length < model.ids.length / 2;
  shareable("projection", false);
  sub.textContent = "";
  box.className = "fd-proj";
  box.appendChild(
    el("p", {
      class: "fd-muted",
      text: early
        ? "Projections start once the first matchweek is played."
        : "Simulating the rest of the season…",
    }),
  );
  if (!early) state.coming.push(project(model, eloReady));
}

/* The space at once. The projection once the Elo history is in (teams start from their pre-season rating), and
   after first paint: the simulation takes a moment and nothing else waits on it. */
async function project(model, eloReady) {
  renderProjection(computeProjection(model, null, 1), true);
  const elo = await eloReady;
  await new Promise((done) => {
    setTimeout(done, 30);
  });
  if (state.model !== model) return;
  state.projection = computeProjection(model, preseasonElo(elo));
  renderProjection(state.projection);
  renderTeamProjection();
}

/* Each team's Elo rating going into the shown season, or null without the history. */
function preseasonElo(elo) {
  if (!elo || elo.league !== state.data.league.id) return null;
  const year = state.data.season.year;
  const out = {};
  state.model.ids.forEach((id) => {
    const team = elo.data.teams[String(id)];
    const season = team && eloForSeason(team.series, year);
    if (season) out[id] = season.start;
  });
  return out;
}

function computeProjection(model, elo, runs = SIM_RUNS) {
  const fit = Models.fitStrengths(model.played, model.ids, elo);
  // xPts rates this season's performances alone, so it leaves the Elo prior out.
  const xpts = Models.expectedPoints(
    Models.fitStrengths(model.played, model.ids),
    model.played,
    model.ids,
  );
  const current = currentTable();
  const table = {};
  current.forEach((r) => {
    table[r.id] = r;
  });
  const remaining = model.upcoming.concat(model.live);
  const sim = remaining.length
    ? Models.simulate(
        fit,
        table,
        remaining,
        model.ids,
        runs,
        (state.data.league.id || 1) * 10000 + (state.data.season.year || 0),
      )
    : null;
  return {
    fit: fit,
    xpts: xpts,
    table: table,
    sim: sim,
    remaining: remaining.length,
  };
}

/* The odds columns of a league that clubs go up from. */
const SHORT = {
  "Automatic promotion": "Top two",
  "Promotion play-offs": "Play-offs",
  Relegation: "Go down",
};

/* Odds columns: the title, then each table zone. */
function oddsColumns() {
  const cols = [{ label: "Title", from: 1, to: 1, kind: "title" }];
  const { zones } = state.model;
  const goingUp = zones.some((z) => z.label === "Automatic promotion");
  zones.forEach((z) => {
    if (z.from === 1 && z.to === 1) return;
    cols.push({ ...z, label: (goingUp && SHORT[z.label]) || z.label });
  });
  return cols;
}

/* The points won on the pitch: expected points don't know of any taken off. */
function pointsWon(row) {
  return 3 * row.w + row.d;
}

/* "30–40", or "−8 to −2", because a dash beside a minus sign is hard to read. */
function rangeText(low, high) {
  return low < 0 ? `${points(low)} to ${points(high)}` : `${low}–${high}`;
}

function zoneOdds(sim, col) {
  let p = 0;
  for (let pos = col.from; pos <= col.to; pos++) p += sim.posProb[pos - 1] || 0;
  return p;
}

function oddsText(p) {
  if (p <= 0) return "–";
  if (p < 0.005) return "<1%";
  if (p > 0.995) return ">99%";
  return `${Math.round(p * 100)}%`;
}

/* `waiting` draws one that nobody sees under the message, for the space that the real one will need. */
/** @param {any} proj @param {boolean} [waiting] */
function renderProjection(proj, waiting) {
  const model = state.model;
  const box = document.getElementById("fd-proj");
  const sub = document.getElementById("fd-proj-sub");
  const facts = state.data.table_facts;
  const ids = model.ids.slice();
  const prior = waiting || proj.fit.eloPrior;
  if (proj.sim) {
    sub.textContent =
      SIM_RUNS.toLocaleString() +
      " simulations of the " +
      proj.remaining +
      " games left, from a goals model of each team's attack and defence" +
      (prior ? ", starting from pre-season Elo" : "") + // season.css has a copy
      ". Each run also varies team strength by how sure the model is of it. Bars show the middle 80% of final points.";
    ids.sort(
      (a, b) =>
        proj.sim[b].meanPts - proj.sim[a].meanPts ||
        proj.table[b].pts - proj.table[a].pts,
    );
  } else {
    sub.textContent =
      "Season complete. Expected points show what each team's goals for and against were worth, against the points it " +
      (facts ? "won on the pitch." : "got.");
    ids.sort((a, b) => proj.table[a].pos - proj.table[b].pos);
  }
  const cols = proj.sim ? oddsColumns() : [];
  const axis = projectionAxis(proj, ids);
  const head = el(
    "tr",
    null,
    el(
      "th",
      { scope: "col", class: "fd-col-pos" },
      el("abbr", {
        title: proj.sim ? "Projected position" : "Final position",
        text: "#",
      }),
    ),
    el("th", { scope: "col", class: "fd-col-team", text: "Team" }),
    el(
      "th",
      { scope: "col" },
      el("abbr", { title: "Points now", text: "Pts" }),
    ),
    el(
      "th",
      { scope: "col" },
      el("abbr", {
        title:
          "Expected points from goals for and against, for the games played",
        text: "xPts",
      }),
    ),
    proj.sim
      ? [
          el("th", {
            scope: "col",
            class: "fd-proj-range-col",
            text: "Final points",
          }),
          cols.map((c) =>
            el("th", {
              scope: "col",
              class: "fd-proj-odds-col",
              text: c.label,
            }),
          ),
        ]
      : null,
  );
  const body = el("tbody");
  ids.forEach((id, i) => {
    const team = model.teams.get(id);
    const row = proj.table[id];
    const diff = pointsWon(row) - proj.xpts[id];
    const tr = el(
      "tr",
      { "data-team": id },
      el(
        "td",
        { class: "fd-col-pos" },
        el("span", { class: "fd-pos", text: i + 1 }),
      ),
      el("td", { class: "fd-col-team" }, tableTeamButton(team)),
      el("td", { class: "fd-num", text: points(row.pts) }),
      el(
        "td",
        { class: "fd-num fd-proj-xpts" },
        el("span", { text: fmt(proj.xpts[id], 1) }),
        el("span", {
          class:
            "fd-proj-diff" +
            (diff >= 1.5 ? " is-over" : diff <= -1.5 ? " is-under" : ""),
          title:
            diff >= 0
              ? `${fmt(diff, 1)} points more than the goals suggest`
              : `${fmt(-diff, 1)} points fewer than the goals suggest`,
          text: (diff >= 0 ? "+" : "−") + fmt(Math.abs(diff), 1),
        }),
      ),
    );
    if (proj.sim) {
      const s = proj.sim[id];
      tr.appendChild(
        el("td", { class: "fd-proj-range-col" }, rangeBar(s, row.pts, axis)),
      );
      cols.forEach((c) => {
        const p = zoneOdds(s, c);
        const bad = c.kind === "rel" || c.kind === "playoff";
        const cell = el("td", {
          class:
            "fd-proj-odds" +
            (bad ? " is-bad" : "") +
            (p <= 0 ? " is-zero" : ""),
          text: oddsText(p),
        });
        cell.style.setProperty("--p", Math.min(p, 1).toFixed(3));
        tr.appendChild(cell);
      });
    }
    body.appendChild(tr);
  });
  const notes = ids.map((id) => {
    const taken = deductionText(facts, id, lastIndex());
    return taken && `${model.teams.get(id).name}: ${taken}.`;
  });
  if (proj.sim)
    notes.push(
      "A model, not a crystal ball: it knows only this season's goals" +
        (prior ? " and each team's pre-season Elo" : "") + // and of this
        ", nothing about injuries, transfers or form swings." +
        (facts
          ? " Expected points are compared with the points won on the pitch."
          : ""),
    );
  const table = el(
    "table",
    { class: `fd-table${waiting ? "" : " fd-proj-table"}` },
    el("thead", null, head),
    body,
  );
  const wrap = el("div", { class: "fd-table-wrap" }, table);
  const hint =
    proj.sim &&
    el("p", { class: "fd-proj-scroll", text: "scroll for chances" });
  if (!waiting) clear(box);
  shareable("projection", !waiting);
  box.className = `fd-proj${waiting ? " is-waiting" : prior ? "" : " is-unrated"}`;
  append(box, [
    hint,
    wrap,
    notes.map((text) => text && el("p", { class: "fd-proj-note", text: text })),
  ]);
  if (!hint) return;
  // How wide the table is depends on the league's headings and on the screen.
  const fit = () => {
    hint.hidden = wrap.scrollWidth <= wrap.clientWidth;
  };
  fit(); // now too, or the cards below would jump
  const sizes = new ResizeObserver(fit);
  sizes.observe(wrap);
  sizes.observe(table);
}

function projectionAxis(proj, ids) {
  let lo = Infinity,
    hi = -Infinity;
  ids.forEach((id) => {
    if (proj.sim) {
      lo = Math.min(lo, proj.sim[id].lowPts);
      hi = Math.max(hi, proj.sim[id].highPts);
    }
    lo = Math.min(lo, proj.table[id].pts);
    hi = Math.max(hi, proj.table[id].pts);
  });
  return { lo: lo < 0 ? lo - 2 : Math.max(0, lo - 2), hi: hi + 2 };
}

function rangeBar(s, now, axis) {
  const span = Math.max(axis.hi - axis.lo, 1);
  const at = (v) => `${((v - axis.lo) / span) * 100}%`;
  const mean = Math.round(s.meanPts);
  return el(
    "div",
    {
      class: "fd-range",
      title:
        "Now " +
        points(now) +
        " · projected " +
        points(mean) +
        " (" +
        rangeText(s.lowPts, s.highPts) +
        " in 8 of 10 runs)",
    },
    el("span", { class: "fd-range-now", style: { left: at(now) } }),
    el("span", {
      class: "fd-range-band",
      style: {
        left: at(s.lowPts),
        width: `${((s.highPts - s.lowPts) / span) * 100}%`,
      },
    }),
    el("span", { class: "fd-range-mean", style: { left: at(s.meanPts) } }),
    el("span", { class: "fd-range-label", text: points(mean) }),
  );
}

/* Team tab: projected points and the chance of each final position. */
export function renderTeamProjection() {
  const box = document.getElementById("fd-team-proj");
  if (!box) return;
  clear(box);
  const proj = state.projection;
  const id = state.team;
  shareable("finish", proj);
  if (!proj) {
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text:
          state.model.played.length < state.model.ids.length / 2
            ? "Projections start once the first matchweek is played."
            : "Simulating…",
      }),
    );
    return;
  }
  const won = pointsWon(proj.table[id]);
  const diff = won - proj.xpts[id];
  const lines = [];
  if (proj.sim) {
    const s = proj.sim[id];
    const likely = s.posProb.indexOf(Math.max.apply(null, s.posProb)) + 1;
    lines.push(
      el(
        "p",
        { class: "fd-proj-team-line" },
        el("strong", { text: `${points(Math.round(s.meanPts))} pts` }),
        el("span", {
          text:
            " projected (" +
            rangeText(s.lowPts, s.highPts) +
            "). Most likely " +
            ordinal(likely) +
            ", " +
            oddsText(s.posProb[likely - 1]) +
            ".",
        }),
      ),
    );
  }
  lines.push(
    el("p", {
      class: "fd-proj-team-line fd-muted",
      text:
        "Expected points so far " +
        fmt(proj.xpts[id], 1) +
        " against " +
        won +
        (state.data.table_facts ? " won on the pitch (" : " actual (") +
        (diff >= 0 ? "+" : "−") +
        fmt(Math.abs(diff), 1) +
        ").",
    }),
  );
  box.appendChild(el("div", null, lines));
  if (proj.sim) box.appendChild(positionOdds(proj.sim[id].posProb));
}

function positionOdds(posProb) {
  const n = posProb.length;
  const width = 560,
    height = 120,
    pad = { l: 4, r: 4, t: 14, b: 18 };
  const innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  const slot = innerW / n,
    barW = Math.max(slot - 3, 2);
  const top = Math.max.apply(null, posProb.concat([0.01]));
  const s = svg("svg", {
    class: "fd-odds-chart",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "Chance of each final position",
  });
  state.model.zones.forEach((z) => {
    if (z.from > n) return;
    s.appendChild(
      svg("rect", {
        class: `fd-band fd-band--${z.kind}`,
        x: pad.l + (z.from - 1) * slot,
        width: (Math.min(z.to, n) - z.from + 1) * slot,
        y: pad.t,
        height: innerH,
      }),
    );
  });
  posProb.forEach((p, i) => {
    const h = (p / top) * innerH;
    const x = pad.l + i * slot + (slot - barW) / 2;
    if (p > 0)
      s.appendChild(
        svg(
          "rect",
          {
            class: "fd-odds-bar",
            x: x,
            width: barW,
            y: pad.t + innerH - Math.max(h, 1.5),
            height: Math.max(h, 1.5),
            rx: Math.min(4, barW / 2),
          },
          svg("title", { text: `${ordinal(i + 1)}: ${oddsText(p)}` }),
        ),
      );
    if (p >= top * 0.25 && p >= 0.05)
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: x + barW / 2,
          y: pad.t + innerH - h - 3,
          "text-anchor": "middle",
          text: `${Math.round(p * 100)}%`,
        }),
      );
    if (i === 0 || i === n - 1 || (i + 1) % 5 === 0)
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: x + barW / 2,
          y: height - 4,
          "text-anchor": "middle",
          text: ordinal(i + 1),
        }),
      );
  });
  return s;
}
