import { on } from "./events.js";
import { state } from "./state.js";
import {
  clear,
  currentView,
  el,
  pathFor,
  shareable,
  svg,
  teamButton,
  yearDateFmt,
} from "./dom.js";
import { currentTable } from "./model.js";
import { hideTip, showTip } from "./tooltip.js";

/* Fetch (or reuse) the league's Elo history. Resolves to it, or null if unavailable. */
export function loadElo() {
  const league = state.data.league.id;
  if (state.elo && state.elo.league === league) {
    renderElo();
    renderTeamElo();
    return Promise.resolve(state.elo);
  }
  state.elo = null;
  renderElo();
  if (!state.data.elo_url || !league) return Promise.resolve(null);
  return fetch(`${state.data.elo_url}?league=${encodeURIComponent(league)}`, {
    headers: { Accept: "application/json" },
  })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((data) => {
      if (state.data.league.id !== league) return null;
      const { shared } = data;
      data.shared = checkedShared(shared);
      if (shared && !data.shared)
        console.error("The leagues' shared ratings could not be read:", shared);
      state.elo = { league: league, data: data };
      renderElo();
      renderTeamElo();
      return state.elo;
    })
    .catch(() => {
      if (state.data.league.id === league)
        sayInstead("Couldn't load the ratings just now.");
      return null;
    });
}

/* A message in place of the ratings, over an empty row for each club that will have one, so that the cards below
   stay put when they come. Nobody is rated before a game. */
function sayInstead(text) {
  shareable("ratings", false);
  clear(document.getElementById("fd-elo")).append(
    el("li", { class: "fd-muted", text }),
    ...currentTable()
      .filter((row) => row.p)
      .map(() => el("li", { class: "fd-elo-waiting", text: "\u00a0" })),
  );
}

const EPOCH_DAY = 86400000;

const isText = (value) => typeof value === "string";

/* What the league shares with another on its rating scale, or null if it hasn't the shape used here. */
function checkedShared(raw) {
  const sound =
    Array.isArray(raw?.leagues) &&
    raw.leagues.length === 2 &&
    [...raw.leagues, raw.other, raw.since, raw.club_url].every(isText) &&
    Array.isArray(raw.movers);
  return sound ? raw : null;
}

/* One club's line through both leagues, or null if it hasn't the shape used here. */
function checkedClubElo(raw) {
  const { series, seasons, lower } = raw ?? {};
  const sound =
    Array.isArray(series) &&
    series.length > 0 &&
    series.every(
      (p) => Array.isArray(p) && [0, 1, 2].every((i) => Number.isFinite(p[i])),
    ) &&
    Array.isArray(seasons) &&
    seasons.length > 0 &&
    seasons.every((s) => [s?.year, s?.start, s?.end].every(Number.isFinite)) &&
    Array.isArray(lower?.years) &&
    [raw.name, lower.name, lower.text].every(isText);
  return sound ? raw : null;
}

/* A team's rating at the end of the shown season, and at its start. */
export function eloForSeason(series, year) {
  let start = null,
    end = null;
  for (let i = 0; i < series.length; i++) {
    if (series[i][1] !== year) continue;
    if (start === null) start = series[i][2];
    end = series[i][2];
  }
  return start === null ? null : { start: start, end: end };
}

function renderElo() {
  const list = clear(document.getElementById("fd-elo"));
  const sub = document.getElementById("fd-elo-sub");
  sub.textContent = "Team strength from every stored result.";
  if (!state.elo) {
    sayInstead("Loading ratings…");
    return;
  }
  const data = state.elo.data;
  const shared = data.shared;
  const year = state.data.season.year;
  const rows = [];
  state.model.ids.forEach((id) => {
    const t = data.teams[String(id)];
    const r = t && eloForSeason(t.series, year);
    if (r) rows.push({ id: id, end: r.end, change: r.end - r.start });
  });
  if (!rows.length) {
    if (!shared)
      sub.textContent =
        "Team strength from every stored result in this league. 1500 is average.";
    sayInstead("No ratings for this season yet.");
    return;
  }
  const average = rows.reduce((sum, r) => sum + r.end, 0) / rows.length;
  // season.css has a copy of the first, to keep its space.
  sub.textContent = shared
    ? `Team strength from every stored result in the ${shared.leagues[0]} and ${shared.leagues[1]}, on one scale. The average club in this league is on ${Math.round(average)}. Change is over this season.`
    : "Team strength from every result in this league since " +
      data.seasons[0].label +
      ", weighted by margin and opponent. 1500 is average; change is over this season.";
  shareable("ratings", true);
  rows.sort((a, b) => b.end - a.end);
  const hi = rows[0].end,
    lo = rows[rows.length - 1].end;
  rows.forEach((r, i) => {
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
              width: `${hi > lo ? 15 + ((r.end - lo) / (hi - lo)) * 85 : 100}%`,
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

/* The line the Team tab wants now: one club's, as asked for from the page's league. */
const clubKey = () => `${state.data.league.id}/${state.team}`;

/* Fetch the club's line through both leagues, unless it is here or on its way. */
function loadClubElo(url) {
  const key = clubKey();
  const known = state.clubElo[key];
  if (known && known !== "failed") return;
  state.clubElo[key] = "loading";
  state.coming.push(
    fetch(`${url}?league=${state.data.league.id}&team=${state.team}`, {
      headers: { Accept: "application/json" },
    })
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((raw) => checkedClubElo(raw) ?? Promise.reject(raw))
      .catch((error) => {
        console.error("A club's rating line could not be loaded:", error);
        return "failed";
      })
      .then((found) => {
        state.clubElo[key] = found;
        if (key !== clubKey()) return; // another club or league by now
        hideTip(); // it may be about the chart that this replaces
        drawTeamElo();
      }),
  );
}

/* Team tab: the team's rating across every stored season, of both leagues if they share a scale. */
export function renderTeamElo() {
  const shared = ratingsHere()?.shared;
  if (currentView() === "team" && shared?.movers.includes(state.team))
    loadClubElo(shared.club_url);
  drawTeamElo();
}

/* The ratings, once they are the page's league's: just after a change of league they are the last one's. */
function ratingsHere() {
  return state.elo?.league === state.data.league.id ? state.elo?.data : null;
}

/* The sentence under the chart about the other league's seasons, with a key to their mark once they are shown.
   Screen readers say it when it changes, so it is left alone when it doesn't. */
function saySeasons(text, shown) {
  const sentence = document.getElementById("fd-elo-seasons");
  if (sentence.textContent !== text) sentence.textContent = text;
  sentence.classList.toggle("has-key", shown);
}

function drawTeamElo() {
  const box = document.getElementById("fd-team-elo");
  if (!box) return;
  clear(box);
  const data = ratingsHere();
  const t = data?.teams[String(state.team)];
  shareable("rating", t?.series.length);
  if (!t?.series.length) {
    saySeasons("", false);
    box.appendChild(
      el("p", {
        class: "fd-muted",
        text: data ? "No rating history for this team." : "Loading ratings…",
      }),
    );
    return;
  }
  const own = { name: t.name, seasons: data.seasons, series: t.series };
  const shared = data.shared;
  if (!shared?.movers.includes(state.team)) {
    saySeasons("", false);
    box.appendChild(eloChart(own, !!shared));
  } else {
    const found = state.clubElo[clubKey()];
    const joined = typeof found === "object" ? found : null;
    saySeasons(
      joined
        ? `${joined.lower.name} seasons shown: ${joined.lower.text}.`
        : `${shared.other} seasons ${found === "failed" ? "couldn't be loaded just now" : "are loading"}`,
      !!joined,
    );
    box.appendChild(eloChart(joined ?? own, true));
  }
  if (shared)
    box.appendChild(
      el(
        "p",
        { class: "fd-elo-note" },
        svg(
          "svg",
          { class: "fd-elo-key", width: 20, height: 2, "aria-hidden": "true" },
          svg("line", { class: "fd-elo-avg", x2: 20, y1: 1, y2: 1 }),
        ),
        `1500: where ${shared.leagues[0]} clubs started in ${shared.since}`,
      ),
    );
}

on("team:shown", renderTeamElo);

/* `line` is {name, seasons, series} and, through two leagues, `lower`. `shared`: its league shares a scale. */
/** @param {any} line @param {boolean} [shared] */
function eloChart(line, shared) {
  const { name, seasons, series, lower } = line;
  const width = 900,
    height = 220,
    pad = { l: 40, r: 14, t: 12, b: 24 };
  const innerW = width - pad.l - pad.r,
    innerH = height - pad.t - pad.b;
  const d0 = seasons[0].start,
    d1 = seasons[seasons.length - 1].end;
  let lo = 1500,
    hi = 1500;
  series.forEach((p) => {
    lo = Math.min(lo, p[2]);
    hi = Math.max(hi, p[2]);
  });
  lo = Math.floor((lo - 20) / 50) * 50;
  hi = Math.ceil((hi + 20) / 50) * 50;
  const x = (day) => pad.l + ((day - d0) / Math.max(d1 - d0, 1)) * innerW;
  const y = (r) => pad.t + (1 - (r - lo) / (hi - lo)) * innerH;
  const s = svg("svg", {
    class: "fd-elo-chart",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": `${name} Elo rating by date`,
  });
  const shown = state.data.season.year;
  seasons.forEach((season, i) => {
    if (lower?.years.includes(season.year)) {
      // Up to the next season if that is in the lower league too, so that a run of them is one mark.
      const next = seasons[i + 1];
      const end = lower.years.includes(next?.year) ? next.start : season.end;
      s.appendChild(
        svg("rect", {
          class: "fd-elo-lower",
          x: x(season.start),
          y: pad.t,
          width: Math.max(x(end) - x(season.start), 2),
          height: innerH,
        }),
      );
    }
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
  const step = hi - lo > 300 ? 100 : 50;
  // Where the words under the chart explain 1500, the lines start on a multiple of the step, to include it.
  const first = shared ? Math.ceil(lo / step) * step : lo;
  for (let g = first; g <= hi; g += step) {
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
  let runs = [],
    current = [];
  series.forEach((p, i) => {
    const prev = series[i - 1];
    if (prev && p[1] - prev[1] > 1) {
      runs.push(current);
      current = [];
    }
    current.push([x(p[0]), y(p[2])]);
  });
  runs.push(current);
  runs.forEach((pts) => {
    if (pts.length > 1)
      s.appendChild(
        svg("path", { class: "fd-elo-line", d: pathFor(pts, false) }),
      );
  });
  const peak = series.reduce((a, b) => (b[2] > a[2] ? b : a));
  const last = series[series.length - 1];
  [peak, last].forEach((p, i) => {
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
      text: `Peak ${Math.round(peak[2])}`,
    }),
  );
  // Hover: the nearest rating to the pointer, by date.
  const guide = svg("line", {
    class: "fd-elo-guide",
    y1: pad.t,
    y2: pad.t + innerH,
    visibility: "hidden",
  });
  const marker = svg("circle", {
    class: "fd-elo-dot",
    r: 4,
    visibility: "hidden",
  });
  s.appendChild(guide);
  s.appendChild(marker);
  const hit = svg("rect", {
    x: pad.l,
    y: pad.t,
    width: innerW,
    height: innerH,
    fill: "transparent",
  });
  hit.addEventListener("pointermove", (event) => {
    const box = s.getBoundingClientRect();
    const px = ((event.clientX - box.left) / box.width) * width;
    let best = series[0];
    series.forEach((p) => {
      if (Math.abs(x(p[0]) - px) < Math.abs(x(best[0]) - px)) best = p;
    });
    guide.setAttribute("x1", String(x(best[0])));
    guide.setAttribute("x2", String(x(best[0])));
    guide.setAttribute("visibility", "visible");
    marker.setAttribute("cx", String(x(best[0])));
    marker.setAttribute("cy", String(y(best[2])));
    marker.setAttribute("visibility", "visible");
    showTip(
      el(
        "div",
        null,
        el("strong", { text: Math.round(best[2]) }),
        el("span", {
          text: ` · ${yearDateFmt.format(new Date(best[0] * EPOCH_DAY))}`,
        }),
      ),
      event.clientX,
      event.clientY,
    );
  });
  hit.addEventListener("pointerleave", () => {
    guide.setAttribute("visibility", "hidden");
    marker.setAttribute("visibility", "hidden");
    hideTip();
  });
  s.appendChild(hit);
  return s;
}
