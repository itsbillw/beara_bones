/*
 * Football page: an animated season race, a table you can scrub through time, a team
 * spotlight with form, fixtures and head-to-head, plus each matchweek's fixtures and results,
 * a results grid, an attack/defence scatter and season records.
 *
 * Every football fact arrives precomputed (the dbt marts, served by
 * data/serving_payload.py, whose docstring is the full contract). These modules only reshape
 * and draw them; goals_model.js adds the projection. The season payload:
 *   teams, matches (each with k, the matchweek that first counts it), zones, total_rounds;
 *   snapshots  [label, short, round, cutoff, count] per matchweek k (0 = Start);
 *   table      the overall table at the last k: [team, p, w, d, l, gf, ga, pts, [m...]],
 *              rows in position order, form as its last five games (indexes into matches);
 *   series     [team, [pos], [pts], [gd]] per team, each list indexed by k;
 *   team_stats TEAM_STATS_COLUMNS per team; records [record, m, team, value] in display
 *              order; game_state {teams: GAME_STATE_TEAM_COLUMNS rows, league: row|null};
 *   fixtures   what the fixtures card adds to matches (which page opens, the play-off games,
 *              who went up and down), or null without a card; fixtures_model.js words it and
 *              fixtures.js draws it;
 *   table_facts  who won, went up and went down, points deductions and notes, or null without;
 *              table_model.js words them for the table and wherever else points show.
 * The tables at earlier matchweeks and the home, away, form and half-time views come from
 * the tables endpoint ({view: [table per k]}), fetched once right after the first render.
 *
 * No libraries: plain SVG and DOM. Team names come from data, so text is only ever set
 * with textContent (the el() helper), never innerHTML.
 *
 * This file names every module, so the browser fetches them all at once instead of finding
 * them one level at a time. Only landing.js isn't here: a visitor without a link to a card
 * never needs it. No module may import one that imports it back (see events.js).
 */
import "./events.js";
import "./state.js";
import "./dom.js";
import "./model.js";
import "./goals_model.js";
import "./fixtures_model.js";
import "./table_model.js";
import "./tooltip.js";
import "./kpis.js";
import "./race.js";
import "./table.js";
import "./fixtures.js";
import "./player.js";
import "./tabs.js";
import "./elo.js";
import "./projection.js";
import "./game_state.js";
import "./team.js";
import "./scatter.js";
import "./records.js";
import "./grid.js";
import "./controls.js";
import { init } from "./start.js";

const initial = document.getElementById("fd-season-data");
const named = document.getElementById("fd-link");
const link = named ? JSON.parse(named.textContent) : undefined;

const data = initial
  ? JSON.parse(initial.textContent)
  : { matches: [], teams: [], league: {}, season: {} };
const loaded = init(data, link);
if (link)
  import("./landing.js")
    .then(({ land }) => land(link.show, loaded, data))
    .catch(console.error); // the page then opens at its top
