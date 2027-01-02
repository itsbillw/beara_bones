import { state } from "./state.js";
import {
  plain,
  root,
  setRaceGroup,
  setRaceMode,
  setTableView,
  settle,
} from "./dom.js";
import { lastIndex } from "./model.js";
import { applyRaceHighlight, buildRace } from "./race.js";
import { renderTable } from "./table.js";
import { pause, setupPlayer, showLatest } from "./player.js";
import { init } from "./start.js";

document.querySelectorAll("[data-race-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    setRaceMode(btn.dataset.raceMode);
    if (state.raceMode === "position" && state.k < 1) {
      state.k = Math.min(1, lastIndex());
      state.t = state.k;
    }
    setupPlayer();
    buildRace();
    settle();
  });
});

document.querySelectorAll("[data-race-group]").forEach((btn) => {
  btn.addEventListener("click", () => {
    setRaceGroup(btn.dataset.raceGroup);
    applyRaceHighlight();
    settle();
  });
});

document.querySelectorAll("[data-table-view]").forEach((btn) => {
  btn.addEventListener("click", () => {
    setTableView(btn.dataset.tableView);
    renderTable(true);
    settle();
  });
});

document.querySelectorAll("[data-show-latest]").forEach((btn) => {
  btn.addEventListener("click", () => {
    showLatest();
    btn.closest(".fd-card").querySelector(".fd-card-title").focus(); // the button has gone
  });
});

let failures = 0; // in a row

// Captured: the fixtures card stops the second click of a double click.
root.addEventListener(
  "click",
  async (event) => {
    const button = /** @type {Element} */ (event.target).closest(
      "[data-share]:not([aria-busy])",
    );
    if (!button) return;
    button.setAttribute("aria-busy", "true");
    try {
      (await import("./share.js")).openShare(button);
      failures = 0;
    } catch (error) {
      console.error(error);
      window.Feedback?.toast(
        failures++
          ? "Still couldn't open that. Check your connection, then reload the page."
          : "Couldn't open that just now. Please try again.",
        { variant: "warning" },
      );
    }
    button.removeAttribute("aria-busy");
  },
  true,
);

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
    .then(async (r) => {
      if (!r.ok) throw r.status;
      const data = await r.json();
      // The update: api_etag in data/http_cache.py.
      const tag = /^(W\/)?"([1-9]\d*)-/.exec(r.headers.get("ETag"));
      if (tag) root.dataset.update = tag[2];
      const url = plain(window.location.href);
      params.forEach((value, key) => {
        url.searchParams.set(key, value);
      });
      if (
        data.teams.length &&
        state.team !== null &&
        !data.teams.some((t) => t.id === state.team)
      )
        url.searchParams.delete("team");
      history.replaceState(null, "", url);
      init(data);
      settle();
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
