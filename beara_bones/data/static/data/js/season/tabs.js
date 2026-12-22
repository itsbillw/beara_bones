import { emit } from "./events.js";
import { state } from "./state.js";
import { root } from "./dom.js";
import { rebuildRaceIfResized } from "./race.js";
import { pause } from "./player.js";

// Overview (league-wide charts) and Team (one team's spotlight). The view is kept
// in the URL (?view=team) so it survives reloads, links and the Back button.

var tabs = Array.from(root.querySelectorAll(".fd-tab"));

export function currentView() {
  var active = tabs.find(function (tab) {
    return tab.getAttribute("aria-selected") === "true";
  });
  return active ? active.dataset.view : "overview";
}

function showView(view) {
  tabs.forEach(function (tab) {
    var on = tab.dataset.view === view;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).hidden = !on;
  });
  if (view === "overview") {
    // The race chart is sized from its container, which has no width while hidden.
    rebuildRaceIfResized();
  } else {
    pause();
    state.teamSeen = true;
    emit("team:shown");
  }
}

export function setView(view, push) {
  if (view === currentView()) return;
  showView(view);
  var url = new URL(window.location.href);
  if (view === "team") url.searchParams.set("view", "team");
  else url.searchParams.delete("view");
  if (push) history.pushState(null, "", url);
  else history.replaceState(null, "", url);
}

tabs.forEach(function (tab, i) {
  tab.addEventListener("click", function () {
    setView(tab.dataset.view, true);
  });
  tab.addEventListener("keydown", function (event) {
    var next = {
      ArrowLeft: i - 1,
      ArrowRight: i + 1,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    var target = tabs[(next + tabs.length) % tabs.length];
    target.focus();
    setView(target.dataset.view, true);
  });
});

window.addEventListener("popstate", function () {
  var params = new URL(window.location.href).searchParams;
  showView(params.get("view") === "team" ? "team" : "overview");
  var team = Number(params.get("team"));
  if (state.model && team && team !== state.team)
    emit("team:pick", team, false);
});
