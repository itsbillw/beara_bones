import { emit } from "./events.js";
import { state } from "./state.js";
import {
  REDUCED_MOTION,
  clear,
  crest,
  dateFmt,
  el,
  longDateFmt,
  opponentOf,
  root,
  signed,
  teamButton,
} from "./dom.js";
import { lastIndex, resultOf, standings, zoneFor } from "./model.js";
import { setFocus } from "./race.js";

/*
 * Fetch every view's table at every k, once per season (a call while they are in or on
 * their way does nothing). A table that waited for them draws when they land. If they
 * can't be had, a table that waited falls back to the overall table as it stands (the one
 * the payload carries) and says so; the next table that needs them asks again.
 */
export function loadTables() {
  const model = state.model;
  if (model.tables || model.tablesLoading) return;
  const data = state.data;
  model.tablesLoading = true;
  const url =
    root.dataset.tablesUrl +
    "?league=" +
    encodeURIComponent(data.league.id) +
    "&season=" +
    encodeURIComponent(data.season.year);
  fetch(url, { headers: { Accept: "application/json" } })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((tables) => {
      // Every view at every matchweek, or none.
      const complete = ["overall", "home", "away", "form", "ht"].every(
        (view) =>
          tables[view] && tables[view].length === model.snapshots.length,
      );
      if (!complete) return Promise.reject("incomplete");
      model.tablesLoading = false;
      if (state.model !== model) return; // a season since switched away from
      model.tables = tables;
      if (model.tablesWanted) renderTable(false);
    })
    .catch(() => {
      model.tablesLoading = false;
      if (state.model !== model || !model.tablesWanted) return;
      emit("tables:failed");
    });
}

let rowNodes = new Map();

/* Forget the last season's rows, so its teams don't slide into the next one's places. */
export function clearTable() {
  rowNodes = new Map();
  clear(document.querySelector("#fd-table tbody"));
}

export function renderTable(animate) {
  const model = state.model;
  const tbody = document.querySelector("#fd-table tbody");
  const rows = standings(state.k, state.tableView);
  if (!rows) {
    // An earlier matchweek or another view, before the tables have landed: they draw it.
    model.tablesWanted = true;
    if (!model.tables && !model.tablesLoading) loadTables();
    return;
  }
  model.tablesWanted = false;
  const prevPos = new Map();
  if (state.k > 1 && state.tableView === "overall")
    model.ids.forEach((id) => {
      prevPos.set(id, model.series[id].pos[state.k - 1]);
    });
  const showNext = state.k === lastIndex() && state.tableView === "overall";
  const nextGame = nextFixtures();
  const maxPts = Math.max.apply(null, rows.map((r) => r.pts).concat([1]));

  const before = new Map();
  if (animate && !REDUCED_MOTION) {
    rowNodes.forEach((tr, id) => {
      before.set(id, tr.getBoundingClientRect().top);
    });
  }

  rows.forEach((r) => {
    const team = model.teams.get(r.id);
    let tr = rowNodes.get(r.id);
    if (!tr) {
      tr = el("tr", { "data-team": r.id });
      tr.addEventListener("pointerenter", () => {
        setFocus(r.id);
      });
      tr.addEventListener("pointerleave", () => {
        setFocus(null);
      });
      rowNodes.set(r.id, tr);
    }
    const oldPts = tr.dataset.pts;
    clear(tr);
    const zone = state.tableView === "overall" ? zoneFor(r.pos) : null;
    tr.className = zone ? `fd-zone--${zone.kind}` : "";
    if (state.picked && state.team === r.id) tr.classList.add("is-selected");
    const moved = prevPos.has(r.id) ? prevPos.get(r.id) - r.pos : 0;
    tr.appendChild(
      el(
        "td",
        { class: "fd-col-pos" },
        el("span", { class: "fd-pos", text: r.pos }),
        el("span", {
          class:
            "fd-move " +
            (moved > 0 ? "is-up" : moved < 0 ? "is-down" : "is-same"),
          title: moved
            ? (moved > 0 ? "Up " : "Down ") + Math.abs(moved)
            : "No change",
          text: moved > 0 ? "▲" : moved < 0 ? "▼" : "•",
        }),
      ),
    );
    tr.appendChild(
      el("th", { scope: "row", class: "fd-col-team" }, tableTeamButton(team)),
    );
    tr.appendChild(el("td", { class: "fd-col-played", text: r.p }));
    tr.appendChild(el("td", { class: "fd-col-wide", text: r.w }));
    tr.appendChild(el("td", { class: "fd-col-wide", text: r.d }));
    tr.appendChild(el("td", { class: "fd-col-wide", text: r.l }));
    tr.appendChild(el("td", { class: "fd-col-wide", text: r.gf }));
    tr.appendChild(el("td", { class: "fd-col-wide", text: r.ga }));
    tr.appendChild(
      el("td", {
        class: r.gd > 0 ? "fd-pos-gd" : r.gd < 0 ? "fd-neg-gd" : "",
        text: signed(r.gd),
      }),
    );
    const ptsCell = el(
      "td",
      { class: "fd-col-pts" },
      el("span", {
        class: "fd-pts-bar",
        style: { width: `${(r.pts / maxPts) * 100}%` },
        "aria-hidden": "true",
      }),
      el("strong", { text: r.pts }),
    );
    if (oldPts !== undefined && Number(oldPts) !== r.pts && animate)
      ptsCell.classList.add("is-bumped");
    tr.dataset.pts = r.pts;
    tr.appendChild(ptsCell);
    tr.appendChild(
      el("td", { class: "fd-col-form" }, formPills(r.form.slice(-5), r.id)),
    );
    const nextCell = el("td", { class: "fd-col-next" });
    const ng = showNext ? nextGame.get(r.id) : null;
    if (ng) {
      const opp = opponentOf(ng, r.id);
      nextCell.appendChild(
        el(
          "span",
          {
            class: "fd-next",
            title:
              (ng.home === r.id ? "vs " : "at ") +
              opp.name +
              (ng.when ? ` · ${longDateFmt.format(ng.when)}` : ""),
          },
          crest(opp, 20),
          el("small", { text: ng.home === r.id ? "H" : "A" }),
        ),
      );
    }
    tr.appendChild(nextCell);
    tbody.appendChild(tr);
  });

  if (before.size) {
    rowNodes.forEach((tr, id) => {
      const old = before.get(id);
      if (old === undefined) return;
      const delta = old - tr.getBoundingClientRect().top;
      if (Math.abs(delta) < 1) return;
      tr.animate(
        [
          { transform: `translateY(${delta}px)` },
          { transform: "translateY(0)" },
        ],
        { duration: 360, easing: "cubic-bezier(.2,.8,.2,1)" },
      );
    });
  }

  const sub = document.getElementById("fd-table-sub");
  const view = {
    overall: "",
    home: "Home games only",
    away: "Away games only",
    form: "Last six games",
    ht: "If every game had ended at half time",
  }[state.tableView];
  sub.textContent =
    (state.k === lastIndex()
      ? "As it stands"
      : `After ${model.snapshots[state.k].label.toLowerCase()}`) +
    (view ? ` · ${view}` : "") +
    (state.k !== lastIndex()
      ? " · drag the slider above to travel in time"
      : "");
}

// Phones show the three-letter code; the full name stays for screen readers (season.css).
export function tableTeamButton(team) {
  const button = teamButton(team);
  button.lastElementChild.classList.add("fd-team-full");
  button.appendChild(
    el("span", {
      class: "fd-team-short",
      text: team.short,
      "aria-hidden": "true",
    }),
  );
  return button;
}

function formPills(entries, teamId) {
  return el(
    "span",
    { class: "fd-form" },
    entries.map((f, i) => {
      const res = resultOf(f.match, teamId);
      const opp = opponentOf(f.match, teamId);
      return el("span", {
        class:
          "fd-pill fd-pill--" +
          f.r.toLowerCase() +
          (i === entries.length - 1 ? " is-latest" : ""),
        title:
          res.gf +
          "–" +
          res.ga +
          (res.home ? " vs " : " at ") +
          opp.name +
          " · " +
          dateFmt.format(f.match.when),
        text: f.r,
      });
    }),
  );
}

function nextFixtures() {
  const next = new Map();
  state.model.upcoming.forEach((m) => {
    if (!next.has(m.home)) next.set(m.home, m);
    if (!next.has(m.away)) next.set(m.away, m);
  });
  return next;
}

export function renderZones() {
  const list = clear(document.getElementById("fd-zones"));
  state.model.zones.forEach((z) => {
    list.appendChild(
      el("li", { class: `fd-zone fd-zone-key--${z.kind}`, text: z.label }),
    );
  });
}
