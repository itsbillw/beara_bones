import { state } from "./state.js";
import { pressed, root } from "./dom.js";
import { buildModel, currentTable, lastIndex } from "./model.js";
import { hideFixtures, renderFixtures } from "./fixtures.js";
import { renderKpis } from "./kpis.js";
import { buildRace } from "./race.js";
import { clearTable, loadTables, renderTable, renderZones } from "./table.js";
import { checkedFacts } from "./table_model.js";
import { setupPlayer } from "./player.js";
import { currentView } from "./tabs.js";
import { renderTeam, renderTeamPicker, updateTeamTab } from "./team.js";
import { renderScatter } from "./scatter.js";
import { renderRecords } from "./records.js";
import { renderGameState } from "./game_state.js";
import { loadElo } from "./elo.js";
import { scheduleProjection } from "./projection.js";
import { renderGrid } from "./grid.js";

export function init(data) {
  state.data = data;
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
  const htButton = document.querySelector('[data-table-view="ht"]');
  htButton.hidden = !state.model.hasHt;
  if (!state.model.hasHt && state.tableView === "ht") {
    state.tableView = "overall";
    pressed(
      "[data-table-view]",
      document.querySelector('[data-table-view="overall"]'),
    );
  }
  clearTable();
  state.k = lastIndex();
  state.t = state.k;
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
  if (state.team === null) state.team = currentTable()[0].id;
  state.teamSeen = currentView() === "team";

  // First, so that the key figures can tell whether the card shows.
  try {
    renderFixtures();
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
  scheduleProjection(loadElo());
  root.classList.add("is-ready");
  loadTables();
}
