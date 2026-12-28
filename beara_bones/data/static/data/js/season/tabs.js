import { emit } from "./events.js";
import { state } from "./state.js";
import { root } from "./dom.js";
import { rebuildRaceIfResized } from "./race.js";
import { pause } from "./player.js";

// Overview (league-wide charts) and Team (one team's spotlight). The view is kept
// in the URL (?view=team) so it survives reloads, links and the Back button.

const tabs = Array.from(root.querySelectorAll(".fd-tab"));

export function currentView() {
  const active = tabs.find(
    (tab) => tab.getAttribute("aria-selected") === "true",
  );
  return active ? active.dataset.view : "overview";
}

function showView(view) {
  tabs.forEach((tab) => {
    const on = tab.dataset.view === view;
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
  state.opened = null;
  showView(view);
  const url = new URL(window.location.href);
  if (view === "team") url.searchParams.set("view", "team");
  else url.searchParams.delete("view");
  if (push) history.pushState(null, "", url);
  else history.replaceState(null, "", url);
}

tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => {
    setView(tab.dataset.view, true);
  });
  tab.addEventListener("keydown", (event) => {
    const next = {
      ArrowLeft: i - 1,
      ArrowRight: i + 1,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const target = tabs[(next + tabs.length) % tabs.length];
    target.focus();
    setView(target.dataset.view, true);
  });
});

window.addEventListener("popstate", () => {
  const params = new URL(window.location.href).searchParams;
  const view = params.get("view") === "team" ? "team" : "overview";
  // A jump to a part of the Overview comes here too, but is no way back to it.
  const back = view === "overview" && currentView() === "team";
  // The club changes while the Team tab is hidden, so that only one on show has its ratings fetched.
  if (back) showView(view);
  const team = Number(params.get("team"));
  if (state.model && team && team !== state.team)
    emit("team:pick", team, false);
  if (back) emit("overview:back");
  else showView(view);
});
