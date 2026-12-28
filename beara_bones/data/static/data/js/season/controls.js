import { state } from "./state.js";
import { pressed, root } from "./dom.js";
import { lastIndex } from "./model.js";
import { applyRaceHighlight, buildRace } from "./race.js";
import { renderTable } from "./table.js";
import { pause, setupPlayer } from "./player.js";
import { init } from "./start.js";

document.querySelectorAll("[data-race-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.raceMode = btn.dataset.raceMode;
    pressed("[data-race-mode]", btn);
    document.getElementById("fd-race-title").nextElementSibling.textContent =
      state.raceMode === "position"
        ? "League position after every matchweek, with the table zones behind. Hover a line for the result behind each step."
        : "Every team's points, matchweek by matchweek. Hover a line for the result behind each step.";
    if (state.raceMode === "position" && state.k < 1) {
      state.k = Math.min(1, lastIndex());
      state.t = state.k;
    }
    setupPlayer();
    buildRace();
  });
});

document.querySelectorAll("[data-race-group]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.raceGroup = btn.dataset.raceGroup;
    pressed("[data-race-group]", btn);
    applyRaceHighlight();
  });
});

document.querySelectorAll("[data-table-view]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.tableView = btn.dataset.tableView;
    pressed("[data-table-view]", btn);
    renderTable(true);
  });
});

const picker = /** @type {HTMLFormElement} */ (
  document.getElementById("fd-picker")
);

/* The picker's league and season, as the season API's parameters. */
function pickedParams() {
  const params = new URLSearchParams();
  new FormData(picker).forEach((value, key) => {
    params.append(key, String(value));
  });
  return params;
}

// Season labels follow the league's calendar: "2025/26" (August–May) or "2025" (calendar year).
function relabelSeasons() {
  const league = /** @type {HTMLSelectElement} */ (
    document.getElementById("fd-league")
  );
  const chosen = league.options[league.selectedIndex];
  const calendar = chosen ? chosen.dataset.calendar : "split";
  document
    .querySelectorAll("#fd-season option[data-split]")
    .forEach((option) => {
      option.textContent =
        calendar === "calendar"
          ? option.dataset.calendar
          : option.dataset.split;
    });
}

picker.addEventListener("change", (event) => {
  if (
    event.target &&
    /** @type {HTMLInputElement} */ (event.target).id === "fd-league"
  )
    relabelSeasons();
  const params = pickedParams();
  loadSeason(params);
});

function loadSeason(params) {
  pause();
  root.classList.add("is-loading");
  fetch(`${root.dataset.seasonUrl}?${params.toString()}`, {
    headers: { Accept: "application/json" },
  })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((data) => {
      const url = new URL(window.location.href);
      params.forEach((value, key) => {
        url.searchParams.set(key, value);
      });
      if (state.team !== null && !data.teams.some((t) => t.id === state.team))
        url.searchParams.delete("team");
      history.replaceState(null, "", url);
      init(data);
    })
    .catch(() => {
      if (window.Feedback)
        window.Feedback.toast("Couldn't load that season.", {
          variant: "warning",
        });
    })
    .finally(() => {
      root.classList.remove("is-loading");
    });
}

document.addEventListener("football:refresh", () => {
  loadSeason(pickedParams());
});
