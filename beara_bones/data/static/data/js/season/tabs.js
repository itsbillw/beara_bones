import { emit } from "./events.js";
import { state } from "./state.js";
import { currentView, described, root, settle } from "./dom.js";
import { rebuildRaceIfResized } from "./race.js";
import { pause } from "./player.js";

// Overview (league-wide charts) and Team (one team's spotlight). The view is kept
// in the URL (?view=team) so it survives reloads, links and the Back button.

const tabs = Array.from(root.querySelectorAll(".fd-tab"));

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

export function setView(view) {
  if (view === currentView()) return;
  state.opened = null;
  settle(); // so that Back never brings a link's words back
  showView(view);
  const url = new URL(window.location.href);
  if (view === "team") url.searchParams.set("view", "team");
  else url.searchParams.delete("view");
  history.pushState(null, "", url);
  settle();
}

tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => {
    setView(tab.dataset.view);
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
    setView(target.dataset.view);
  });
});

window.addEventListener("popstate", () => {
  const jump = window.location.search === described;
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
  if (!jump) settle();
});
