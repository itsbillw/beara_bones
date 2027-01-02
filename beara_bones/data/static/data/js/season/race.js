import { emit } from "./events.js";
import { state } from "./state.js";
import { clear, crest, el, ordinal, pathFor, points, svg } from "./dom.js";
import { currentTable, lastIndex } from "./model.js";
import { spread } from "./spread.js";
import { changeText } from "./table_model.js";
import { hideTip, matchLine, showTip } from "./tooltip.js";

const race = { svg: null, lines: new Map(), ends: new Map(), dims: null };

function raceDims(container) {
  const width = Math.max(container.clientWidth, 320);
  const compact = width < 640;
  return {
    width: width,
    height: compact ? 380 : 500,
    m: {
      top: 16,
      right: compact ? 72 : 144,
      bottom: 34,
      left: compact ? 30 : 40,
    },
    marker: compact ? 8 : 10,
    name: compact ? 24 : 32, // how far right of its marker a name starts
    compact: compact,
  };
}

function raceScales() {
  const model = state.model;
  const d = race.dims;
  const innerW = d.width - d.m.left - d.m.right;
  const innerH = d.height - d.m.top - d.m.bottom;
  // The axis ends at the last matchweek played, not the season's last round. Before
  // the first one, it spans the season ahead.
  const playedRounds = model.snapshots.length - 1;
  const maxRound = playedRounds >= 1 ? playedRounds : Math.max(model.rounds, 1);
  const x = (k) => d.m.left + (k / maxRound) * innerW;
  let y;
  if (state.raceMode === "position") {
    const n = Math.max(model.ids.length, 2);
    y = (pos) => d.m.top + ((pos - 1) / (n - 1)) * innerH;
  } else {
    const totals = model.ids.flatMap((id) => model.series[id].pts);
    const max = Math.max(10, Math.ceil((Math.max(...totals) * 1.08) / 10) * 10);
    // Points taken off can leave a club below zero.
    const min = Math.min(0, Math.floor(Math.min(...totals) / 10) * 10);
    y = (pts) => d.m.top + ((max - pts) / (max - min)) * innerH;
    y.max = max;
    y.min = min;
  }
  return { x: x, y: y, innerW: innerW, innerH: innerH, maxRound: maxRound };
}

function valueAt(id, k) {
  const s = state.model.series[id];
  if (state.raceMode !== "position") return s.pts[k];
  // Before the first matchweek the clubs are in the order of the table below.
  return (
    s.pos[Math.max(k, 1)] ||
    s.pos[1] ||
    currentTable().find((row) => row.id === id).pos
  );
}

/** Where the lines start: nobody has a position before the first matchweek. */
function firstIndex() {
  return state.raceMode === "position" ? Math.min(1, lastIndex()) : 0;
}

/** The place in the table at the last matchweek before `t`, for teams level on points. */
function place(id, t) {
  return state.model.series[id].pos[Math.floor(t)] || 0;
}

function interpolated(id, t) {
  const lo = Math.floor(t),
    hi = Math.min(lo + 1, lastIndex()),
    f = t - lo;
  const a = valueAt(id, lo),
    b = valueAt(id, hi);
  return a + (b - a) * f;
}

export function buildRace() {
  const container = clear(document.getElementById("fd-race-chart"));
  const model = state.model;
  race.dims = raceDims(container);
  lastWidth = container.clientWidth;
  race.lines = new Map();
  race.ends = new Map();
  const d = race.dims;
  const sc = raceScales();
  race.scales = sc;

  const root = svg("svg", {
    class: "fd-race-svg",
    viewBox: `0 0 ${d.width} ${d.height}`,
    width: d.width,
    height: d.height,
    role: "img",
    "aria-label":
      "Points race: each team's cumulative points by matchweek. The league table below has the same data.",
  });
  race.svg = root;

  // Zone bands (position mode) and grid.
  const grid = svg("g", { class: "fd-race-grid" });
  if (state.raceMode === "position") {
    model.zones.forEach((z) => {
      if (z.from > model.ids.length) return; // not all the clubs are in the games yet
      const y0 =
        sc.y(z.from) - sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
      const y1 = sc.y(z.to) + sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
      grid.appendChild(
        svg("rect", {
          class: `fd-band fd-band--${z.kind}`,
          x: d.m.left,
          width: sc.innerW,
          y: Math.max(y0, d.m.top - 6),
          height:
            Math.min(y1, d.m.top + sc.innerH + 6) - Math.max(y0, d.m.top - 6),
        }),
      );
    });
    [1, 5, 10, 15, 20].forEach((p) => {
      if (p > model.ids.length) return;
      grid.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: d.m.left - 8,
          y: sc.y(p) + 4,
          "text-anchor": "end",
          text: p,
        }),
      );
    });
  } else {
    const { min, max } = sc.y;
    const step = max > 60 ? 20 : 10;
    // Zero is always one of them, and so is the lowest, whatever the step.
    const values = new Set([min]);
    for (let v = Math.ceil(min / step) * step; v <= max; v += step)
      values.add(v);
    values.forEach((v) => {
      grid.appendChild(
        svg("line", {
          class: v === 0 && min < 0 && "is-zero",
          x1: d.m.left,
          x2: d.m.left + sc.innerW,
          y1: sc.y(v),
          y2: sc.y(v),
        }),
      );
      grid.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: d.m.left - 8,
          y: sc.y(v) + 4,
          "text-anchor": "end",
          text: points(v),
        }),
      );
    });
  }
  const step = sc.maxRound > 30 ? 5 : sc.maxRound > 12 ? 2 : 1;
  const ticks = [];
  for (let k = step; k <= sc.maxRound; k += step) {
    const tick = svg("text", {
      class: "fd-axis-label",
      x: sc.x(k),
      y: d.height - 12,
      "text-anchor": "middle",
      text: k,
    });
    ticks.push(tick);
    grid.appendChild(tick);
  }
  const axisTitle = svg("text", {
    class: "fd-axis-title",
    x: d.m.left,
    y: d.height - 12,
    "text-anchor": "start",
    text: d.compact ? "MW" : "Matchweek",
  });
  grid.appendChild(axisTitle);
  root.appendChild(grid);

  race.cursor = svg("line", {
    class: "fd-race-cursor",
    y1: d.m.top,
    y2: d.m.top + sc.innerH,
  });
  root.appendChild(race.cursor);

  const linesG = svg("g", { class: "fd-race-lines" });
  const endsG = svg("g", { class: "fd-race-ends" });
  model.ids.forEach((id) => {
    const team = model.teams.get(id);
    const path = svg("path", {
      class: "fd-race-line",
      stroke: team.color,
      "data-team": id,
    });
    linesG.appendChild(path);
    race.lines.set(id, path);
    const g = svg("g", { class: "fd-race-end", "data-team": id });
    g.appendChild(svg("path", { class: "fd-race-lead", stroke: team.color }));
    g.appendChild(svg("circle", { r: d.marker, fill: team.color }));
    if (team.crest) {
      const size = d.compact ? 13 : 16;
      g.appendChild(
        svg("image", {
          href: team.crest,
          width: size,
          height: size,
          x: -size / 2,
          y: -size / 2,
        }),
      );
    }
    g.appendChild(
      svg("text", {
        class: "fd-race-label",
        x: d.name,
        y: 4,
        text: d.compact ? team.short : team.name,
      }),
    );
    endsG.appendChild(g);
    race.ends.set(id, g);
  });
  root.appendChild(linesG);
  root.appendChild(endsG);

  const hit = svg("rect", {
    class: "fd-race-hit",
    x: 0,
    y: 0,
    width: d.width,
    height: d.height,
  });
  hit.addEventListener("pointermove", onRaceHover);
  hit.addEventListener("pointerleave", () => {
    setFocus(null);
    hideTip();
    race.cursor.classList.remove("is-on");
  });
  hit.addEventListener("click", () => {
    if (state.focus) emit("team:pick", state.focus, true);
  });
  root.appendChild(hit);

  container.appendChild(root);
  dropTicksUnderTitle(ticks, axisTitle);
  drawRace(state.t);
  applyRaceHighlight();
}

// The axis title sits where the axis starts; drop the matchweek labels it would cover.
// Measured once the chart is on the page (a hidden chart measures nothing and keeps all).
function dropTicksUnderTitle(ticks, title) {
  const box = title.getBBox();
  if (!box.width) return;
  const titleEnd = box.x + box.width + 4;
  ticks.forEach((tick) => {
    if (tick.getBBox().x < titleEnd) tick.remove();
  });
}

export function drawRace(t) {
  if (!race.svg) return;
  const model = state.model;
  const sc = race.scales;
  const d = race.dims;
  const positionMode = state.raceMode === "position";
  const start = firstIndex();
  const labels = [];
  model.ids.forEach((id) => {
    const pts = [];
    const whole = Math.floor(t);
    for (let k = start; k <= whole; k++)
      pts.push([sc.x(k), sc.y(valueAt(id, k))]);
    if (t > whole && t >= start) pts.push([sc.x(t), sc.y(interpolated(id, t))]);
    if (!pts.length) pts.push([sc.x(start), sc.y(valueAt(id, start))]);
    race.lines.get(id).setAttribute("d", pathFor(pts, positionMode));
    const end = pts[pts.length - 1];
    labels.push({ id: id, x: end[0], y: end[1] });
  });
  // Nudge labels apart so they never overlap; the markers themselves stay on their lines.
  // Early in a season most names end up beside another team's marker, so a line leads to each.
  labels.sort((a, b) => a.y - b.y || place(a.id, t) - place(b.id, t));
  const names = spread(
    labels.map((l) => l.y),
    d.compact ? 12 : 15,
    d.m.top,
    d.height - d.m.bottom,
  );
  labels.forEach((l, i) => {
    const g = race.ends.get(l.id);
    g.setAttribute(
      "transform",
      `translate(${l.x.toFixed(1)},${l.y.toFixed(1)})`,
    );
    const shift = names[i] - l.y;
    g.firstChild.setAttribute(
      "d",
      `M${d.marker + 1},0L${d.name - 3},${shift.toFixed(1)}`,
    );
    g.lastChild.setAttribute("y", (shift + 4).toFixed(1));
  });
}

function onRaceHover(event) {
  const model = state.model;
  const sc = race.scales;
  const rect = race.svg.getBoundingClientRect();
  const px = ((event.clientX - rect.left) / rect.width) * race.dims.width;
  const py = ((event.clientY - rect.top) / rect.height) * race.dims.height;
  let k = Math.round(((px - race.dims.m.left) / sc.innerW) * sc.maxRound);
  k = Math.max(firstIndex(), Math.min(k, Math.floor(state.t)));
  let best = null,
    bestDist = Infinity;
  model.ids.forEach((id) => {
    if (!inGroup(id)) return;
    const dist = Math.abs(sc.y(valueAt(id, k)) - py);
    if (dist < bestDist) {
      bestDist = dist;
      best = id;
    }
  });
  if (best === null || bestDist > 40) {
    setFocus(null);
    hideTip();
    race.cursor.classList.remove("is-on");
    return;
  }
  setFocus(best);
  race.cursor.setAttribute("x1", sc.x(k));
  race.cursor.setAttribute("x2", sc.x(k));
  race.cursor.classList.add("is-on");
  const team = model.teams.get(best);
  const s = model.series[best];
  const games = s.games[k] || [];
  const changed = changeText(state.data.table_facts, best, k);
  showTip(
    [
      el(
        "div",
        { class: "fd-tip-head" },
        crest(team, 22),
        el("strong", { text: team.name }),
      ),
      el("div", {
        class: "fd-tip-meta",
        text:
          model.snapshots[k].label +
          " · " +
          points(s.pts[k]) +
          " pts" +
          (s.pos[k] ? ` · ${ordinal(s.pos[k])}` : ""),
      }),
      changed ? el("div", { text: changed }) : null,
      games.map((m) => matchLine(m, best)),
      k > 0 && !games.length
        ? el("div", { class: "fd-tip-meta", text: "No game this matchweek" })
        : null,
    ],
    event.clientX,
    event.clientY,
  );
}

function inGroup(id) {
  if (state.raceGroup === "all") return true;
  const pos = state.model.series[id].pos[lastIndex()] || 0;
  const n = state.model.ids.length;
  return state.raceGroup === "top" ? pos <= 6 : pos > n - 6;
}

export function applyRaceHighlight() {
  if (!race.svg) return;
  // Hover fades everything else; the selected team just stands out a little.
  race.svg.classList.toggle("has-focus", state.focus !== null);
  state.model.ids.forEach((id) => {
    const on = id === state.focus;
    const dim = !inGroup(id);
    // Top six / Bottom six show just those six: a picked team outside them is muted
    // like the rest (hovering a line still brings it up).
    const picked = state.picked && id === state.team && !dim;
    [race.lines.get(id), race.ends.get(id)].forEach((node) => {
      node.classList.toggle("is-focus", on);
      node.classList.toggle("is-selected", picked);
      node.classList.toggle("is-muted", dim && !on);
    });
  });
  [
    state.picked && inGroup(state.team) ? state.team : null,
    state.focus,
  ].forEach((id) => {
    if (id === null || !race.lines.has(id)) return;
    race.lines.get(id).parentNode.appendChild(race.lines.get(id));
    race.ends.get(id).parentNode.appendChild(race.ends.get(id));
  });
}

export function setFocus(id) {
  if (state.focus === id) return;
  state.focus = id;
  applyRaceHighlight();
  document.querySelectorAll("#fd-table tbody tr").forEach((tr) => {
    tr.classList.toggle("is-focus", Number(tr.dataset.team) === id);
  });
}

let resizeTimer;

let lastWidth = 0;

export function rebuildRaceIfResized() {
  const w = document.getElementById("fd-race-chart").clientWidth;
  // Zero while the Overview tab is hidden: wait until it is shown.
  if (state.model && w > 0 && Math.abs(w - lastWidth) > 4) {
    buildRace();
  }
}

window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(rebuildRaceIfResized, 150);
});
