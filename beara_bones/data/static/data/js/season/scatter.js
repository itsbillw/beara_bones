import { state } from "./state.js";
import { clear, crest, el, fmt, ordinal, svg } from "./dom.js";
import { currentTable } from "./model.js";
import { hideTip, showTip } from "./tooltip.js";
import { selectTeam } from "./team.js";

export function renderScatter() {
  var model = state.model;
  var box = clear(document.getElementById("fd-scatter"));
  var rows = currentTable().filter(function (r) {
    return r.p > 0;
  });
  if (!rows.length) {
    box.appendChild(
      el("p", { class: "fd-muted", text: "Waiting for the first results." }),
    );
    return;
  }
  var width = 520,
    height = 400,
    pad = { l: 44, r: 18, t: 18, b: 40 };
  var innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  var gfs = rows.map(function (r) {
    return r.gf / r.p;
  });
  var gas = rows.map(function (r) {
    return r.ga / r.p;
  });
  var xMax = Math.ceil(Math.max.apply(null, gfs) * 2 + 0.5) / 2;
  var yMax = Math.ceil(Math.max.apply(null, gas) * 2 + 0.5) / 2;
  var x = function (v) {
    return pad.l + (v / xMax) * innerW;
  };
  var y = function (v) {
    return pad.t + (v / yMax) * innerH;
  }; // low conceded at the top
  var avgGf =
    gfs.reduce(function (a, b) {
      return a + b;
    }, 0) / gfs.length;
  var avgGa =
    gas.reduce(function (a, b) {
      return a + b;
    }, 0) / gas.length;

  var s = svg("svg", {
    class: "fd-scatter-svg",
    viewBox: "0 0 " + width + " " + height,
    role: "img",
    "aria-label":
      "Goals scored per game against goals conceded per game for every team",
  });
  [
    [pad.l, pad.t, x(avgGf) - pad.l, y(avgGa) - pad.t, "Tight"],
    [x(avgGf), pad.t, pad.l + innerW - x(avgGf), y(avgGa) - pad.t, "Dominant"],
    [
      pad.l,
      y(avgGa),
      x(avgGf) - pad.l,
      pad.t + innerH - y(avgGa),
      "Struggling",
    ],
    [
      x(avgGf),
      y(avgGa),
      pad.l + innerW - x(avgGf),
      pad.t + innerH - y(avgGa),
      "Entertainers",
    ],
  ].forEach(function (q, i) {
    s.appendChild(
      svg("rect", {
        class: "fd-quad fd-quad--" + i,
        x: q[0],
        y: q[1],
        width: Math.max(q[2], 0),
        height: Math.max(q[3], 0),
      }),
    );
    var tx = i % 2 ? q[0] + q[2] - 8 : q[0] + 8;
    var ty = i < 2 ? q[1] + 16 : q[1] + q[3] - 8;
    s.appendChild(
      svg("text", {
        class: "fd-quad-label",
        x: tx,
        y: ty,
        "text-anchor": i % 2 ? "end" : "start",
        text: q[4],
      }),
    );
  });
  s.appendChild(
    svg("line", {
      class: "fd-avg",
      x1: x(avgGf),
      x2: x(avgGf),
      y1: pad.t,
      y2: pad.t + innerH,
    }),
  );
  s.appendChild(
    svg("line", {
      class: "fd-avg",
      x1: pad.l,
      x2: pad.l + innerW,
      y1: y(avgGa),
      y2: y(avgGa),
    }),
  );
  for (var v = 0; v <= xMax; v += 0.5) {
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: x(v),
        y: height - 22,
        "text-anchor": "middle",
        text: v.toFixed(1),
      }),
    );
  }
  for (v = 0; v <= yMax; v += 0.5) {
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: pad.l - 8,
        y: y(v) + 4,
        "text-anchor": "end",
        text: v.toFixed(1),
      }),
    );
  }
  s.appendChild(
    svg("text", {
      class: "fd-axis-title",
      x: pad.l + innerW / 2,
      y: height - 4,
      "text-anchor": "middle",
      text: "Scored per game →",
    }),
  );
  s.appendChild(
    svg("text", {
      class: "fd-axis-title",
      x: 12,
      y: pad.t + innerH / 2,
      "text-anchor": "middle",
      transform: "rotate(-90 12 " + (pad.t + innerH / 2) + ")",
      text: "← Conceded per game",
    }),
  );

  rows.forEach(function (r) {
    var team = model.teams.get(r.id);
    var cx = x(r.gf / r.p),
      cy = y(r.ga / r.p);
    var g = svg("g", {
      class: "fd-dot",
      transform: "translate(" + cx + "," + cy + ")",
      tabindex: 0,
      "data-pick-team": r.id,
      role: "button",
      "aria-label":
        team.name +
        ": " +
        fmt(r.gf / r.p) +
        " scored, " +
        fmt(r.ga / r.p) +
        " conceded per game",
    });
    g.appendChild(svg("circle", { r: 13, fill: team.color }));
    if (team.crest)
      g.appendChild(
        svg("image", {
          href: team.crest,
          width: 18,
          height: 18,
          x: -9,
          y: -9,
        }),
      );
    g.addEventListener("pointerenter", function (event) {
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
              ordinal(r.pos) +
              " · " +
              r.gf +
              " scored, " +
              r.ga +
              " conceded in " +
              r.p,
          }),
        ],
        event.clientX,
        event.clientY,
      );
    });
    g.addEventListener("pointerleave", hideTip);
    g.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectTeam(r.id, true);
      }
    });
    s.appendChild(g);
  });
  box.appendChild(s);
}
