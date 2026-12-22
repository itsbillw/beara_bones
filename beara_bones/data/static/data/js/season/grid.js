import { state } from "./state.js";
import { clear, crest, dateFmt, el, longDateFmt } from "./dom.js";
import { currentTable } from "./model.js";

export function renderGrid() {
  var model = state.model;
  var grid = clear(document.getElementById("fd-grid"));
  var order = currentTable().map(function (r) {
    return r.id;
  });
  var lookup = new Map();
  model.matches.forEach(function (m) {
    lookup.set(m.home + ":" + m.away, m);
  });

  var head = el(
    "tr",
    null,
    el(
      "th",
      { class: "fd-grid-corner", scope: "col" },
      el("span", { class: "visually-hidden", text: "Home team" }),
    ),
  );
  order.forEach(function (id, col) {
    var t = model.teams.get(id);
    head.appendChild(
      el(
        "th",
        { scope: "col", "data-col": col, title: t.name },
        crest(t, 20),
        el("span", { class: "fd-grid-code", text: t.short }),
      ),
    );
  });
  grid.appendChild(el("thead", null, head));

  var tbody = el("tbody");
  order.forEach(function (homeId) {
    var ht = model.teams.get(homeId);
    var tr = el(
      "tr",
      null,
      el(
        "th",
        { scope: "row" },
        el(
          "button",
          {
            type: "button",
            class: "fd-team-link",
            "data-team": homeId,
            title: ht.name,
          },
          crest(ht, 20),
          el("span", { text: ht.short }),
        ),
      ),
    );
    order.forEach(function (awayId, col) {
      if (homeId === awayId) {
        tr.appendChild(
          el("td", {
            class: "fd-grid-self",
            "data-col": col,
            "aria-hidden": "true",
          }),
        );
        return;
      }
      var m = lookup.get(homeId + ":" + awayId);
      var at = model.teams.get(awayId);
      if (!m) {
        tr.appendChild(el("td", { "data-col": col }));
      } else if (m.state === "played" || m.state === "live") {
        var tone = m.hg > m.ag ? "w" : m.hg === m.ag ? "d" : "l";
        tr.appendChild(
          el("td", {
            class:
              "fd-grid-res fd-grid-res--" +
              tone +
              (m.state === "live" ? " is-live" : ""),
            "data-col": col,
            title:
              ht.name +
              " " +
              m.hg +
              "–" +
              m.ag +
              " " +
              at.name +
              (m.when ? " · " + dateFmt.format(m.when) : ""),
            text: m.hg + "–" + m.ag,
          }),
        );
      } else {
        tr.appendChild(
          el("td", {
            class: "fd-grid-todo",
            "data-col": col,
            title:
              ht.name +
              " v " +
              at.name +
              (m.when ? " · " + longDateFmt.format(m.when) : ""),
            text: m.when ? dateFmt.format(m.when) : "TBC",
          }),
        );
      }
    });
    tbody.appendChild(tr);
  });
  grid.appendChild(tbody);
}

var gridEl = document.getElementById("fd-grid");

gridEl.addEventListener("pointerover", function (event) {
  var cell = event.target.closest("td, th");
  gridEl.querySelectorAll(".is-cross").forEach(function (c) {
    c.classList.remove("is-cross");
  });
  if (!cell || cell.dataset.col === undefined) return;
  var col = cell.dataset.col;
  gridEl.querySelectorAll('[data-col="' + col + '"]').forEach(function (c) {
    c.classList.add("is-cross");
  });
  cell.parentNode.querySelectorAll("td, th").forEach(function (c) {
    c.classList.add("is-cross");
  });
});

gridEl.addEventListener("pointerleave", function () {
  gridEl.querySelectorAll(".is-cross").forEach(function (c) {
    c.classList.remove("is-cross");
  });
});
