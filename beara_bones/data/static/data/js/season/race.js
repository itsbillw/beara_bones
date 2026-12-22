import { emit } from "./events.js";
import { state } from "./state.js";
import { clear, crest, el, ordinal, pathFor, svg } from "./dom.js";
import { lastIndex } from "./model.js";
import { hideTip, matchLine, showTip } from "./tooltip.js";

var race = { svg: null, lines: new Map(), ends: new Map(), dims: null };

function raceDims(container) {
  var width = Math.max(container.clientWidth, 320);
  var compact = width < 640;
  return {
    width: width,
    height: compact ? 380 : 500,
    m: {
      top: 16,
      right: compact ? 64 : 132,
      bottom: 34,
      left: compact ? 30 : 40,
    },
    compact: compact,
  };
}

function raceScales() {
  var model = state.model;
  var d = race.dims;
  var innerW = d.width - d.m.left - d.m.right;
  var innerH = d.height - d.m.top - d.m.bottom;
  // The axis ends at the last matchweek played, not the season's last round. Before
  // the first one, it spans the season ahead.
  var playedRounds = model.snapshots.length - 1;
  var maxRound = playedRounds >= 1 ? playedRounds : Math.max(model.rounds, 1);
  var x = function (k) {
    return d.m.left + (k / maxRound) * innerW;
  };
  var y;
  if (state.raceMode === "position") {
    var n = Math.max(model.ids.length, 2);
    y = function (pos) {
      return d.m.top + ((pos - 1) / (n - 1)) * innerH;
    };
  } else {
    var top = 0;
    model.ids.forEach(function (id) {
      var pts = model.series[id].pts;
      top = Math.max(top, pts[pts.length - 1]);
    });
    var yMax = Math.max(10, Math.ceil((top * 1.08) / 10) * 10);
    y = function (pts) {
      return d.m.top + innerH - (pts / yMax) * innerH;
    };
    y.max = yMax;
  }
  return { x: x, y: y, innerW: innerW, innerH: innerH, maxRound: maxRound };
}

function valueAt(id, k) {
  var s = state.model.series[id];
  if (state.raceMode === "position") return s.pos[Math.max(k, 1)] || s.pos[1];
  return s.pts[k];
}

function interpolated(id, t) {
  var lo = Math.floor(t),
    hi = Math.min(lo + 1, lastIndex()),
    f = t - lo;
  var a = valueAt(id, lo),
    b = valueAt(id, hi);
  return a + (b - a) * f;
}

export function buildRace() {
  var container = clear(document.getElementById("fd-race-chart"));
  var model = state.model;
  race.dims = raceDims(container);
  lastWidth = container.clientWidth;
  race.lines = new Map();
  race.ends = new Map();
  var d = race.dims;
  var sc = raceScales();
  race.scales = sc;

  var root = svg("svg", {
    class: "fd-race-svg",
    viewBox: "0 0 " + d.width + " " + d.height,
    width: d.width,
    height: d.height,
    role: "img",
    "aria-label":
      "Points race: each team's cumulative points by matchweek. The league table below has the same data.",
  });
  race.svg = root;

  // Zone bands (position mode) and grid.
  var grid = svg("g", { class: "fd-race-grid" });
  if (state.raceMode === "position") {
    model.zones.forEach(function (z) {
      var y0 = sc.y(z.from) - sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
      var y1 = sc.y(z.to) + sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
      grid.appendChild(
        svg("rect", {
          class: "fd-band fd-band--" + z.kind,
          x: d.m.left,
          width: sc.innerW,
          y: Math.max(y0, d.m.top - 6),
          height:
            Math.min(y1, d.m.top + sc.innerH + 6) - Math.max(y0, d.m.top - 6),
        }),
      );
    });
    [1, 5, 10, 15, 20].forEach(function (p) {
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
    for (var v = 0; v <= sc.y.max; v += sc.y.max > 60 ? 20 : 10) {
      grid.appendChild(
        svg("line", {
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
          text: v,
        }),
      );
    }
  }
  var step = sc.maxRound > 30 ? 5 : sc.maxRound > 12 ? 2 : 1;
  var ticks = [];
  for (var k = step; k <= sc.maxRound; k += step) {
    var tick = svg("text", {
      class: "fd-axis-label",
      x: sc.x(k),
      y: d.height - 12,
      "text-anchor": "middle",
      text: k,
    });
    ticks.push(tick);
    grid.appendChild(tick);
  }
  var axisTitle = svg("text", {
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

  var linesG = svg("g", { class: "fd-race-lines" });
  var endsG = svg("g", { class: "fd-race-ends" });
  model.ids.forEach(function (id) {
    var team = model.teams.get(id);
    var path = svg("path", {
      class: "fd-race-line",
      stroke: team.color,
      "data-team": id,
    });
    linesG.appendChild(path);
    race.lines.set(id, path);
    var g = svg("g", { class: "fd-race-end", "data-team": id });
    g.appendChild(svg("circle", { r: d.compact ? 8 : 10, fill: team.color }));
    if (team.crest) {
      var size = d.compact ? 13 : 16;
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
        x: d.compact ? 13 : 16,
        y: 4,
        text: d.compact ? team.short : team.name,
      }),
    );
    endsG.appendChild(g);
    race.ends.set(id, g);
  });
  root.appendChild(linesG);
  root.appendChild(endsG);

  var hit = svg("rect", {
    class: "fd-race-hit",
    x: 0,
    y: 0,
    width: d.width,
    height: d.height,
  });
  hit.addEventListener("pointermove", onRaceHover);
  hit.addEventListener("pointerleave", function () {
    setFocus(null);
    hideTip();
    race.cursor.classList.remove("is-on");
  });
  hit.addEventListener("click", function () {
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
  var box = title.getBBox();
  if (!box.width) return;
  var titleEnd = box.x + box.width + 4;
  ticks.forEach(function (tick) {
    if (tick.getBBox().x < titleEnd) tick.remove();
  });
}

export function drawRace(t) {
  if (!race.svg) return;
  var model = state.model;
  var sc = race.scales;
  var d = race.dims;
  var positionMode = state.raceMode === "position";
  var start = positionMode ? 1 : 0;
  var labels = [];
  model.ids.forEach(function (id) {
    var pts = [];
    var whole = Math.floor(t);
    for (var k = start; k <= whole; k++)
      pts.push([sc.x(k), sc.y(valueAt(id, k))]);
    if (t > whole && t >= start) pts.push([sc.x(t), sc.y(interpolated(id, t))]);
    if (!pts.length) pts.push([sc.x(start), sc.y(valueAt(id, start))]);
    race.lines.get(id).setAttribute("d", pathFor(pts, positionMode));
    var end = pts[pts.length - 1];
    labels.push({ id: id, x: end[0], y: end[1] });
  });
  // Nudge labels apart so they never overlap; the markers themselves stay on their lines.
  labels.sort(function (a, b) {
    return a.y - b.y;
  });
  var gap = d.compact ? 12 : 15;
  for (var i = 1; i < labels.length; i++) {
    labels[i].ly = Math.max(
      labels[i].y,
      (labels[i - 1].ly || labels[i - 1].y) + gap,
    );
  }
  if (labels.length) labels[0].ly = labels[0].y;
  var overflow =
    (labels.length ? labels[labels.length - 1].ly : 0) -
    (d.height - d.m.bottom);
  if (overflow > 0)
    labels.forEach(function (l) {
      l.ly -= overflow;
    });
  labels.forEach(function (l) {
    var g = race.ends.get(l.id);
    g.setAttribute(
      "transform",
      "translate(" + l.x.toFixed(1) + "," + l.y.toFixed(1) + ")",
    );
    g.lastChild.setAttribute("y", (l.ly - l.y + 4).toFixed(1));
  });
}

function onRaceHover(event) {
  var model = state.model;
  var sc = race.scales;
  var rect = race.svg.getBoundingClientRect();
  var px = ((event.clientX - rect.left) / rect.width) * race.dims.width;
  var py = ((event.clientY - rect.top) / rect.height) * race.dims.height;
  var k = Math.round(((px - race.dims.m.left) / sc.innerW) * sc.maxRound);
  var start = state.raceMode === "position" ? 1 : 0;
  k = Math.max(start, Math.min(k, Math.floor(state.t)));
  var best = null,
    bestDist = Infinity;
  model.ids.forEach(function (id) {
    if (!inGroup(id)) return;
    var dist = Math.abs(sc.y(valueAt(id, k)) - py);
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
  var team = model.teams.get(best);
  var s = model.series[best];
  var games = s.games[k] || [];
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
          s.pts[k] +
          " pts" +
          (s.pos[k] ? " · " + ordinal(s.pos[k]) : ""),
      }),
      games.map(function (m) {
        return matchLine(m, best);
      }),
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
  var pos = state.model.series[id].pos[lastIndex()] || 0;
  var n = state.model.ids.length;
  return state.raceGroup === "top" ? pos <= 6 : pos > n - 6;
}

export function applyRaceHighlight() {
  if (!race.svg) return;
  // Hover fades everything else; the selected team just stands out a little.
  race.svg.classList.toggle("has-focus", state.focus !== null);
  state.model.ids.forEach(function (id) {
    var on = id === state.focus;
    var dim = !inGroup(id);
    // Top six / Bottom six show just those six: a picked team outside them is muted
    // like the rest (hovering a line still brings it up).
    var picked = state.picked && id === state.team && !dim;
    [race.lines.get(id), race.ends.get(id)].forEach(function (node) {
      node.classList.toggle("is-focus", on);
      node.classList.toggle("is-selected", picked);
      node.classList.toggle("is-muted", dim && !on);
    });
  });
  [
    state.picked && inGroup(state.team) ? state.team : null,
    state.focus,
  ].forEach(function (id) {
    if (id === null || !race.lines.has(id)) return;
    race.lines.get(id).parentNode.appendChild(race.lines.get(id));
    race.ends.get(id).parentNode.appendChild(race.ends.get(id));
  });
}

export function setFocus(id) {
  if (state.focus === id) return;
  state.focus = id;
  applyRaceHighlight();
  document.querySelectorAll("#fd-table tbody tr").forEach(function (tr) {
    tr.classList.toggle("is-focus", Number(tr.dataset.team) === id);
  });
}

var resizeTimer;

var lastWidth = 0;

export function rebuildRaceIfResized() {
  var w = document.getElementById("fd-race-chart").clientWidth;
  // Zero while the Overview tab is hidden: wait until it is shown.
  if (state.model && w > 0 && Math.abs(w - lastWidth) > 4) {
    buildRace();
  }
}

window.addEventListener("resize", function () {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(rebuildRaceIfResized, 150);
});
