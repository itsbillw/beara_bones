import { state } from "./state.js";
import { clear, el, pathFor, svg, teamButton, yearDateFmt } from "./dom.js";
import { hideTip, showTip } from "./tooltip.js";

/* Fetch (or reuse) the league's Elo history. Resolves to it, or null if unavailable. */
export function loadElo() {
  var league = state.data.league.id;
  if (state.elo && state.elo.league === league) {
    renderElo();
    renderTeamElo();
    return Promise.resolve(state.elo);
  }
  state.elo = null;
  renderElo();
  if (!state.data.elo_url || !league) return Promise.resolve(null);
  return fetch(state.data.elo_url + "?league=" + encodeURIComponent(league), {
    headers: { Accept: "application/json" },
  })
    .then(function (r) {
      return r.ok ? r.json() : Promise.reject(r.status);
    })
    .then(function (data) {
      if (state.data.league.id !== league) return null;
      state.elo = { league: league, data: data };
      renderElo();
      renderTeamElo();
      return state.elo;
    })
    .catch(function () {
      var list = clear(document.getElementById("fd-elo"));
      list.appendChild(
        el("li", {
          class: "fd-muted",
          text: "Couldn't load the ratings just now.",
        }),
      );
      return null;
    });
}

var EPOCH_DAY = 86400000;

/* A team's rating at the end of the shown season, and at its start. */
export function eloForSeason(series, year) {
  var start = null,
    end = null;
  for (var i = 0; i < series.length; i++) {
    if (series[i][1] !== year) continue;
    if (start === null) start = series[i][2];
    end = series[i][2];
  }
  return start === null ? null : { start: start, end: end };
}

function renderElo() {
  var list = clear(document.getElementById("fd-elo"));
  var sub = document.getElementById("fd-elo-sub");
  sub.textContent =
    "Team strength from every stored result in this league. 1500 is average.";
  if (!state.elo) {
    list.appendChild(el("li", { class: "fd-muted", text: "Loading ratings…" }));
    return;
  }
  var data = state.elo.data;
  var year = state.data.season.year;
  var rows = [];
  state.model.ids.forEach(function (id) {
    var t = data.teams[String(id)];
    var r = t && eloForSeason(t.series, year);
    if (r) rows.push({ id: id, end: r.end, change: r.end - r.start });
  });
  if (!rows.length) {
    list.appendChild(
      el("li", {
        class: "fd-muted",
        text: "No ratings for this season yet.",
      }),
    );
    return;
  }
  sub.textContent =
    "Team strength from every result in this league since " +
    data.seasons[0].label +
    ", weighted by margin and opponent. 1500 is average; change is over this season.";
  rows.sort(function (a, b) {
    return b.end - a.end;
  });
  var hi = rows[0].end,
    lo = rows[rows.length - 1].end;
  rows.forEach(function (r, i) {
    list.appendChild(
      el(
        "li",
        { class: "fd-elo-row" },
        el("span", { class: "fd-elo-rank", text: i + 1 }),
        teamButton(state.model.teams.get(r.id)),
        el(
          "span",
          { class: "fd-meter fd-elo-meter", "aria-hidden": "true" },
          el("span", {
            style: {
              width:
                (hi > lo ? 15 + ((r.end - lo) / (hi - lo)) * 85 : 100) + "%",
            },
          }),
        ),
        el("strong", { class: "fd-elo-value", text: Math.round(r.end) }),
        el("span", {
          class:
            "fd-elo-change" +
            (r.change >= 1 ? " is-up" : r.change <= -1 ? " is-down" : ""),
          text: (r.change >= 0 ? "+" : "−") + Math.abs(Math.round(r.change)),
        }),
      ),
    );
  });
}

/* Team tab: the team's rating across every stored season of this league. */
export function renderTeamElo() {
  var box = document.getElementById("fd-team-elo");
  if (!box) return;
  clear(box);
  if (!state.elo) {
    box.appendChild(el("p", { class: "fd-muted", text: "Loading ratings…" }));
    return;
  }
  var data = state.elo.data;
  var t = data.teams[String(state.team)];
  if (!t || !t.series.length) {
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text: "No rating history for this team.",
      }),
    );
    return;
  }
  box.appendChild(eloChart(data, t));
}

function eloChart(data, t) {
  var series = t.series;
  var seasons = data.seasons;
  var width = 900,
    height = 220,
    pad = { l: 40, r: 14, t: 12, b: 24 };
  var innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  var d0 = seasons[0].start,
    d1 = seasons[seasons.length - 1].end;
  var lo = 1500,
    hi = 1500;
  series.forEach(function (p) {
    lo = Math.min(lo, p[2]);
    hi = Math.max(hi, p[2]);
  });
  lo = Math.floor((lo - 20) / 50) * 50;
  hi = Math.ceil((hi + 20) / 50) * 50;
  var x = function (day) {
    return pad.l + ((day - d0) / Math.max(d1 - d0, 1)) * innerW;
  };
  var y = function (r) {
    return pad.t + (1 - (r - lo) / (hi - lo)) * innerH;
  };
  var s = svg("svg", {
    class: "fd-elo-chart",
    viewBox: "0 0 " + width + " " + height,
    role: "img",
    "aria-label": t.name + " Elo rating by date",
  });
  var shown = state.data.season.year;
  seasons.forEach(function (season, i) {
    if (season.year === shown)
      s.appendChild(
        svg("rect", {
          class: "fd-elo-current",
          x: x(season.start),
          y: pad.t,
          width: Math.max(x(season.end) - x(season.start), 2),
          height: innerH,
        }),
      );
    if (i > 0)
      s.appendChild(
        svg("line", {
          class: "fd-elo-divider",
          x1: x(season.start),
          x2: x(season.start),
          y1: pad.t,
          y2: pad.t + innerH,
        }),
      );
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: (x(season.start) + x(season.end)) / 2,
        y: height - 6,
        "text-anchor": "middle",
        text: season.label,
      }),
    );
  });
  for (var g = lo; g <= hi; g += hi - lo > 300 ? 100 : 50) {
    s.appendChild(
      svg("line", {
        class: g === 1500 ? "fd-elo-avg" : "fd-elo-gridline",
        x1: pad.l,
        x2: width - pad.r,
        y1: y(g),
        y2: y(g),
      }),
    );
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: pad.l - 6,
        y: y(g) + 4,
        "text-anchor": "end",
        text: g,
      }),
    );
  }
  // One path per unbroken run of seasons: a team out of the league leaves a gap.
  var runs = [],
    current = [];
  series.forEach(function (p, i) {
    var prev = series[i - 1];
    if (prev && p[1] - prev[1] > 1) {
      runs.push(current);
      current = [];
    }
    current.push([x(p[0]), y(p[2])]);
  });
  runs.push(current);
  runs.forEach(function (pts) {
    if (pts.length > 1)
      s.appendChild(
        svg("path", { class: "fd-elo-line", d: pathFor(pts, false) }),
      );
  });
  var peak = series.reduce(function (a, b) {
    return b[2] > a[2] ? b : a;
  });
  var last = series[series.length - 1];
  [peak, last].forEach(function (p, i) {
    s.appendChild(
      svg("circle", {
        class: "fd-elo-dot",
        cx: x(p[0]),
        cy: y(p[2]),
        r: i ? 4.5 : 3.5,
      }),
    );
  });
  s.appendChild(
    svg("text", {
      class: "fd-axis-label fd-elo-peak",
      x: Math.min(Math.max(x(peak[0]), pad.l + 40), width - pad.r - 40),
      y: Math.max(y(peak[2]) - 8, pad.t + 8),
      "text-anchor": "middle",
      text: "Peak " + Math.round(peak[2]),
    }),
  );
  // Hover: the nearest rating to the pointer, by date.
  var guide = svg("line", {
    class: "fd-elo-guide",
    y1: pad.t,
    y2: pad.t + innerH,
    visibility: "hidden",
  });
  var marker = svg("circle", {
    class: "fd-elo-dot",
    r: 4,
    visibility: "hidden",
  });
  s.appendChild(guide);
  s.appendChild(marker);
  var hit = svg("rect", {
    x: pad.l,
    y: pad.t,
    width: innerW,
    height: innerH,
    fill: "transparent",
  });
  hit.addEventListener("pointermove", function (event) {
    var box = s.getBoundingClientRect();
    var px = ((event.clientX - box.left) / box.width) * width;
    var best = series[0];
    series.forEach(function (p) {
      if (Math.abs(x(p[0]) - px) < Math.abs(x(best[0]) - px)) best = p;
    });
    guide.setAttribute("x1", x(best[0]));
    guide.setAttribute("x2", x(best[0]));
    guide.setAttribute("visibility", "visible");
    marker.setAttribute("cx", x(best[0]));
    marker.setAttribute("cy", y(best[2]));
    marker.setAttribute("visibility", "visible");
    showTip(
      el(
        "div",
        null,
        el("strong", { text: Math.round(best[2]) }),
        el("span", {
          text: " · " + yearDateFmt.format(new Date(best[0] * EPOCH_DAY)),
        }),
      ),
      event.clientX,
      event.clientY,
    );
  });
  hit.addEventListener("pointerleave", function () {
    guide.setAttribute("visibility", "hidden");
    marker.setAttribute("visibility", "hidden");
    hideTip();
  });
  s.appendChild(hit);
  return s;
}
