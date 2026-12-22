import { state } from "./state.js";
import { pressed, root } from "./dom.js";
import { lastIndex } from "./model.js";
import { applyRaceHighlight, buildRace } from "./race.js";
import { renderTable } from "./table.js";
import { pause, setupPlayer } from "./player.js";
import { init } from "./start.js";

document.querySelectorAll("[data-race-mode]").forEach(function (btn) {
  btn.addEventListener("click", function () {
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

document.querySelectorAll("[data-race-group]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    state.raceGroup = btn.dataset.raceGroup;
    pressed("[data-race-group]", btn);
    applyRaceHighlight();
  });
});

document.querySelectorAll("[data-table-view]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    state.tableView = btn.dataset.tableView;
    pressed("[data-table-view]", btn);
    renderTable(true);
  });
});

var picker = document.getElementById("fd-picker");

// Season labels follow the league's calendar: "2025/26" (August–May) or "2025" (calendar year).
function relabelSeasons() {
  var league = document.getElementById("fd-league");
  var chosen = league.options[league.selectedIndex];
  var calendar = chosen ? chosen.dataset.calendar : "split";
  document
    .querySelectorAll("#fd-season option[data-split]")
    .forEach(function (option) {
      option.textContent =
        calendar === "calendar"
          ? option.dataset.calendar
          : option.dataset.split;
    });
}

picker.addEventListener("change", function (event) {
  if (event.target && event.target.id === "fd-league") relabelSeasons();
  var params = new URLSearchParams(new FormData(picker));
  loadSeason(params);
});

function loadSeason(params) {
  pause();
  root.classList.add("is-loading");
  fetch(root.dataset.seasonUrl + "?" + params.toString(), {
    headers: { Accept: "application/json" },
  })
    .then(function (r) {
      return r.ok ? r.json() : Promise.reject(r.status);
    })
    .then(function (data) {
      var url = new URL(window.location.href);
      params.forEach(function (value, key) {
        url.searchParams.set(key, value);
      });
      if (
        state.team !== null &&
        !data.teams.some(function (t) {
          return t.id === state.team;
        })
      )
        url.searchParams.delete("team");
      history.replaceState(null, "", url);
      init(data);
    })
    .catch(function () {
      if (window.Feedback)
        window.Feedback.toast("Couldn't load that season.", {
          variant: "warning",
        });
    })
    .finally(function () {
      root.classList.remove("is-loading");
    });
}

document.addEventListener("football:refresh", function () {
  loadSeason(new URLSearchParams(new FormData(picker)));
});
