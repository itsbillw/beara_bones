import { state } from "./state.js";
import {
  currentView,
  describe,
  root,
  setRaceGroup,
  setRaceMode,
  setTableView,
} from "./dom.js";
import { buildModel, currentTable, lastIndex } from "./model.js";
import { hideFixtures, renderFixtures } from "./fixtures.js";
import { renderKpis } from "./kpis.js";
import { buildRace } from "./race.js";
import { clearTable, loadTables, renderTable, renderZones } from "./table.js";
import { checkedFacts } from "./table_model.js";
import { setupPlayer } from "./player.js";
import { renderTeam, renderTeamPicker, updateTeamTab } from "./team.js";
import { renderScatter } from "./scatter.js";
import { renderRecords } from "./records.js";
import { renderGameState } from "./game_state.js";
import { loadElo } from "./elo.js";
import { scheduleProjection } from "./projection.js";
import { renderGrid } from "./grid.js";

/* Show a season, set as the link that opened the page says (page_state in data/share_link.py). Resolves once
   everything that the season loads has come or failed. */
/** @param {any} data @param {any} [link] */
export function init(data, link = {}) {
  state.data = data;
  state.coming = [];
  document.querySelector(".fd-card-season")?.remove();
  const facts = data.table_facts;
  data.table_facts = checkedFacts(facts);
  if (facts && !data.table_facts)
    console.error("The league table's facts could not be read:", facts);
  const hasData = data.matches && data.matches.length > 0;
  document.getElementById("fd-empty").hidden = hasData;
  document.getElementById("fd-body").hidden = !hasData;
  document.getElementById("fd-league-name").textContent =
    data.league.name || "Football";
  document.getElementById("fd-season-label").textContent =
    data.season.label || "";
  if (!hasData) return;

  state.model = buildModel(data);
  state.projection = null;
  root.classList.toggle("is-unplayed", !lastIndex());
  if (link.by) setRaceMode(link.by);
  if (link.clubs) setRaceGroup(link.clubs);
  if (link.table) setTableView(link.table);
  const htButton = document.querySelector('[data-table-view="ht"]');
  htButton.hidden = !state.model.hasHt;
  if (!state.model.hasHt && state.tableView === "ht") {
    setTableView("overall");
  }
  clearTable();
  state.k = link.k ?? lastIndex();
  state.t = state.k;
  const club = state.team;
  const wanted = Number(
    root.dataset.team || new URL(window.location.href).searchParams.get("team"),
  );
  if (!state.picked || !state.model.teams.has(state.team)) {
    state.team = null;
    state.picked = false;
  }
  // A team in the URL was picked earlier (or shared), so it counts as a pick.
  if (wanted && state.model.teams.has(wanted)) {
    state.team = wanted;
    state.picked = true;
  }
  root.dataset.team = "";
  if (state.team === null) {
    state.team = currentTable()[0].id;
    // The server couldn't name it.
    if (currentView() === "team") describe();
  }
  if (state.team !== club) state.h2hOpponent = null;
  if (link.against) {
    state.h2hOpponent = link.against;
    state.h2hPicked = true;
  }
  state.teamSeen = currentView() === "team";

  // First, so that the key figures can tell whether the card shows.
  try {
    renderFixtures(link.page);
  } catch (error) {
    hideFixtures(error);
  }
  renderKpis();
  setupPlayer();
  buildRace();
  renderTable(false);
  renderZones();
  renderTeamPicker();
  renderTeam();
  updateTeamTab();
  renderScatter();
  renderRecords();
  renderGrid();
  renderGameState();
  const ratings = loadElo();
  state.coming.push(ratings);
  scheduleProjection(ratings);
  root.classList.add("is-ready");
  loadTables();
  return everythingIn(state.coming);
}

/* A part may ask for another on its way, which then joins the list. */
async function everythingIn(coming) {
  for (const part of coming) await part.catch(console.error);
}
