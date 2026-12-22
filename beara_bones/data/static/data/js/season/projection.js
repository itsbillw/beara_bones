import { state } from "./state.js";
import { clear, el, fmt, ordinal, svg } from "./dom.js";
import { currentTable } from "./model.js";
import { tableTeamButton } from "./table.js";
import { eloForSeason } from "./elo.js";
import * as Models from "./goals_model.js";

var SIM_RUNS = 5000;

export function scheduleProjection(eloReady) {
  var model = state.model;
  var sub = document.getElementById("fd-proj-sub");
  var box = clear(document.getElementById("fd-proj"));
  if (model.played.length < model.ids.length / 2) {
    sub.textContent = "";
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text: "Projections start once the first matchweek is played.",
      }),
    );
    return;
  }
  sub.textContent = "Simulating the rest of the season…";
  // Once the Elo history is in (teams start from their pre-season rating), and after
  // first paint: the simulation takes a moment and nothing else waits on it.
  var forModel = model;
  Promise.resolve(eloReady)
    .catch(function () {
      return null;
    })
    .then(function (elo) {
      setTimeout(function () {
        if (state.model !== forModel) return;
        state.projection = computeProjection(forModel, preseasonElo(elo));
        renderProjection();
        renderTeamProjection();
      }, 30);
    });
}

/* Each team's Elo rating going into the shown season, or null without the history. */
function preseasonElo(elo) {
  if (!elo || elo.league !== state.data.league.id) return null;
  var year = state.data.season.year;
  var out = {};
  state.model.ids.forEach(function (id) {
    var team = elo.data.teams[String(id)];
    var season = team && eloForSeason(team.series, year);
    if (season) out[id] = season.start;
  });
  return out;
}

function computeProjection(model, elo) {
  var fit = Models.fitStrengths(model.played, model.ids, elo);
  // xPts rates this season's performances alone, so it leaves the Elo prior out.
  var xpts = Models.expectedPoints(
    Models.fitStrengths(model.played, model.ids),
    model.played,
    model.ids,
  );
  var current = currentTable();
  var table = {};
  current.forEach(function (r) {
    table[r.id] = r;
  });
  var remaining = model.upcoming.concat(model.live);
  var sim = remaining.length
    ? Models.simulate(
        fit,
        table,
        remaining,
        model.ids,
        SIM_RUNS,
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

/* Odds columns: the title, then each table zone. */
function oddsColumns() {
  var cols = [{ label: "Title", from: 1, to: 1, kind: "title" }];
  state.model.zones.forEach(function (z) {
    if (z.from === 1 && z.to === 1) return;
    cols.push({ label: z.label, from: z.from, to: z.to, kind: z.kind });
  });
  return cols;
}

function zoneOdds(sim, col) {
  var p = 0;
  for (var pos = col.from; pos <= col.to; pos++) p += sim.posProb[pos - 1] || 0;
  return p;
}

function oddsText(p) {
  if (p <= 0) return "–";
  if (p < 0.005) return "<1%";
  if (p > 0.995) return ">99%";
  return Math.round(p * 100) + "%";
}

function renderProjection() {
  var proj = state.projection;
  var model = state.model;
  var box = clear(document.getElementById("fd-proj"));
  var sub = document.getElementById("fd-proj-sub");
  var ids = model.ids.slice();
  if (proj.sim) {
    sub.textContent =
      SIM_RUNS.toLocaleString() +
      " simulations of the " +
      proj.remaining +
      " games left, from a goals model of each team's attack and defence" +
      (proj.fit.eloPrior ? ", starting from pre-season Elo" : "") +
      ". Each run also varies team strength by how sure the model is of it. Bars show the middle 80% of final points.";
    ids.sort(function (a, b) {
      return (
        proj.sim[b].meanPts - proj.sim[a].meanPts ||
        proj.table[b].pts - proj.table[a].pts
      );
    });
  } else {
    sub.textContent =
      "Season complete. Expected points show what each team's goals for and against were worth, against the points it got.";
    ids.sort(function (a, b) {
      return proj.table[a].pos - proj.table[b].pos;
    });
  }
  var cols = proj.sim ? oddsColumns() : [];
  var axis = projectionAxis(proj, ids);
  var head = el(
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
          cols.map(function (c) {
            return el("th", {
              scope: "col",
              class: "fd-proj-odds-col",
              text: c.label,
            });
          }),
        ]
      : null,
  );
  var body = el("tbody");
  ids.forEach(function (id, i) {
    var team = model.teams.get(id);
    var row = proj.table[id];
    var diff = row.pts - proj.xpts[id];
    var tr = el(
      "tr",
      { "data-team": id },
      el(
        "td",
        { class: "fd-col-pos" },
        el("span", { class: "fd-pos", text: i + 1 }),
      ),
      el("td", { class: "fd-col-team" }, tableTeamButton(team)),
      el("td", { class: "fd-num", text: row.pts }),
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
              ? fmt(diff, 1) + " points more than the goals suggest"
              : fmt(-diff, 1) + " points fewer than the goals suggest",
          text: (diff >= 0 ? "+" : "−") + fmt(Math.abs(diff), 1),
        }),
      ),
    );
    if (proj.sim) {
      var s = proj.sim[id];
      tr.appendChild(
        el("td", { class: "fd-proj-range-col" }, rangeBar(s, row.pts, axis)),
      );
      cols.forEach(function (c) {
        var p = zoneOdds(s, c);
        var bad = c.kind === "rel" || c.kind === "playoff";
        var cell = el("td", {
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
  box.appendChild(
    el(
      "div",
      { class: "fd-table-wrap" },
      el(
        "table",
        { class: "fd-table fd-proj-table" },
        el("thead", null, head),
        body,
      ),
    ),
  );
  if (proj.sim)
    box.appendChild(
      el("p", {
        class: "fd-proj-note",
        text: "A model, not a crystal ball: it knows only this season's goals, nothing about injuries, transfers or form swings.",
      }),
    );
}

function projectionAxis(proj, ids) {
  var lo = Infinity,
    hi = -Infinity;
  ids.forEach(function (id) {
    if (proj.sim) {
      lo = Math.min(lo, proj.sim[id].lowPts);
      hi = Math.max(hi, proj.sim[id].highPts);
    }
    lo = Math.min(lo, proj.table[id].pts);
    hi = Math.max(hi, proj.table[id].pts);
  });
  return { lo: Math.max(0, lo - 2), hi: hi + 2 };
}

function rangeBar(s, now, axis) {
  var span = Math.max(axis.hi - axis.lo, 1);
  var at = function (v) {
    return ((v - axis.lo) / span) * 100 + "%";
  };
  var mean = Math.round(s.meanPts);
  return el(
    "div",
    {
      class: "fd-range",
      title:
        "Now " +
        now +
        " · projected " +
        mean +
        " (" +
        s.lowPts +
        "–" +
        s.highPts +
        " in 8 of 10 runs)",
    },
    el("span", { class: "fd-range-now", style: { left: at(now) } }),
    el("span", {
      class: "fd-range-band",
      style: {
        left: at(s.lowPts),
        width: ((s.highPts - s.lowPts) / span) * 100 + "%",
      },
    }),
    el("span", { class: "fd-range-mean", style: { left: at(s.meanPts) } }),
    el("span", { class: "fd-range-label", text: mean }),
  );
}

/* Team tab: projected points and the chance of each final position. */
export function renderTeamProjection() {
  var box = document.getElementById("fd-team-proj");
  if (!box) return;
  clear(box);
  var proj = state.projection;
  var id = state.team;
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
  var row = proj.table[id];
  var diff = row.pts - proj.xpts[id];
  var lines = [];
  if (proj.sim) {
    var s = proj.sim[id];
    var likely = s.posProb.indexOf(Math.max.apply(null, s.posProb)) + 1;
    lines.push(
      el(
        "p",
        { class: "fd-proj-team-line" },
        el("strong", { text: Math.round(s.meanPts) + " pts" }),
        el("span", {
          text:
            " projected (" +
            s.lowPts +
            "–" +
            s.highPts +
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
        row.pts +
        " actual (" +
        (diff >= 0 ? "+" : "−") +
        fmt(Math.abs(diff), 1) +
        ").",
    }),
  );
  box.appendChild(el("div", null, lines));
  if (proj.sim) box.appendChild(positionOdds(proj.sim[id].posProb));
}

function positionOdds(posProb) {
  var n = posProb.length;
  var width = 560,
    height = 120,
    pad = { l: 4, r: 4, t: 14, b: 18 };
  var innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  var slot = innerW / n,
    barW = Math.max(slot - 3, 2);
  var top = Math.max.apply(null, posProb.concat([0.01]));
  var s = svg("svg", {
    class: "fd-odds-chart",
    viewBox: "0 0 " + width + " " + height,
    role: "img",
    "aria-label": "Chance of each final position",
  });
  state.model.zones.forEach(function (z) {
    if (z.from > n) return;
    s.appendChild(
      svg("rect", {
        class: "fd-band fd-band--" + z.kind,
        x: pad.l + (z.from - 1) * slot,
        width: (Math.min(z.to, n) - z.from + 1) * slot,
        y: pad.t,
        height: innerH,
      }),
    );
  });
  posProb.forEach(function (p, i) {
    var h = (p / top) * innerH;
    var x = pad.l + i * slot + (slot - barW) / 2;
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
          svg("title", { text: ordinal(i + 1) + ": " + oddsText(p) }),
        ),
      );
    if (p >= top * 0.25 && p >= 0.05)
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: x + barW / 2,
          y: pad.t + innerH - h - 3,
          "text-anchor": "middle",
          text: Math.round(p * 100) + "%",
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
