/* What the page shows now, shared by every module. */
export const state = {
  data: null,
  model: null,
  k: 0, // snapshot shown (integer)
  t: 0, // animated position (float)
  raceMode: "points",
  raceGroup: "all",
  tableView: "overall",
  // The team the Team tab shows. Until someone picks one it is just a default (the
  // leader), which the Overview ignores and the tab label keeps quiet about.
  team: null,
  picked: false,
  teamSeen: false,
  opened: null, // the Overview's link that last opened a club: {link, card, id, data}; see team.js
  focus: null,
  playing: false,
  h2hOpponent: null,
  h2hPicked: false,
  coming: [], // a promise for each thing that this season still waits for
  projection: null, // computeProjection's output for this season, filled after first paint
  elo: null, // {league, data} from the Elo API
  clubElo: {}, // by "league/team": a club's line through both leagues, "loading" or "failed"
};
