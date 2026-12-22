import { state } from "./state.js";

var PALETTE = [
  "#ef4444",
  "#3b82f6",
  "#22c55e",
  "#f59e0b",
  "#a855f7",
  "#06b6d4",
  "#ec4899",
  "#84cc16",
  "#f97316",
  "#6366f1",
  "#14b8a6",
  "#e11d48",
  "#0ea5e9",
  "#eab308",
  "#8b5cf6",
  "#10b981",
  "#d946ef",
  "#64748b",
  "#fb7185",
  "#2dd4bf",
];

// The payload reshaped for drawing: Maps and objects keyed by team, dates as Dates.

var TEAM_STATS_COLUMNS = [
  "team",
  "played",
  "ppg",
  "home_ppg",
  "away_ppg",
  "form_ppg",
  "clean_sheets",
  "failed_to_score",
  "gf",
  "ga",
  "best_win_run",
  "best_unbeaten_run",
  "streak_kind",
  "streak_n",
  "last_result",
];

var GAME_STATE_TEAM_COLUMNS = [
  "team",
  "games",
  "lead_w",
  "lead_d",
  "lead_l",
  "lead_n",
  "level_w",
  "level_d",
  "level_l",
  "level_n",
  "behind_w",
  "behind_d",
  "behind_l",
  "behind_n",
  "points_won_from_behind",
  "points_dropped_from_lead",
  "goals_for_1",
  "goals_for_2",
  "goals_against_1",
  "goals_against_2",
];

var GAME_STATE_LEAGUE_COLUMNS = [
  "games",
  "leader_won",
  "leader_drew",
  "leader_lost",
  "level_at_ht",
  "first_half_goals",
  "second_half_goals",
];

function named(columns, row) {
  var out = {};
  columns.forEach(function (c, i) {
    out[c] = row[i];
  });
  return out;
}

export function resultOf(match, teamId) {
  var gf = match.home === teamId ? match.hg : match.ag;
  var ga = match.home === teamId ? match.ag : match.hg;
  return {
    gf: gf,
    ga: ga,
    r: gf > ga ? "W" : gf === ga ? "D" : "L",
    home: match.home === teamId,
  };
}

export function buildModel(data) {
  var teams = new Map();
  data.teams.forEach(function (t, i) {
    teams.set(
      t.id,
      Object.assign({}, t, { color: PALETTE[(i * 7) % PALETTE.length] }),
    );
  });
  var matches = data.matches.map(function (m) {
    return Object.assign({}, m, { when: m.date ? new Date(m.date) : null });
  });
  var played = matches
    .filter(function (m) {
      return m.state === "played" && m.when;
    })
    .sort(function (a, b) {
      return a.when - b.when;
    });
  var upcoming = matches
    .filter(function (m) {
      return m.state === "upcoming";
    })
    .sort(function (a, b) {
      return (a.when || Infinity) - (b.when || Infinity);
    });
  var live = matches.filter(function (m) {
    return m.state === "live";
  });
  var snapshots = data.snapshots.map(function (s) {
    return {
      label: s[0],
      short: s[1],
      round: s[2],
      cutoff: new Date(s[3]),
      count: s[4],
    };
  });

  // Each team's position, points and goal difference at every k, and the games that
  // moved it there (the race chart's hover).
  var series = {};
  data.series.forEach(function (row) {
    series[row[0]] = {
      pos: row[1],
      pts: row[2],
      gd: row[3],
      games: snapshots.map(function () {
        return [];
      }),
    };
  });
  played.forEach(function (m) {
    if (m.k === null || m.k === undefined) return;
    series[m.home].games[m.k].push(m);
    series[m.away].games[m.k].push(m);
  });

  var stats = new Map();
  data.team_stats.forEach(function (row) {
    stats.set(row[0], named(TEAM_STATS_COLUMNS, row));
  });
  var gameState = new Map();
  data.game_state.teams.forEach(function (row) {
    gameState.set(row[0], named(GAME_STATE_TEAM_COLUMNS, row));
  });

  var ids = Array.from(teams.keys());
  var rounds = data.total_rounds || Math.max(snapshots.length - 1, 1);
  return {
    teams: teams,
    ids: ids,
    matches: matches,
    played: played,
    upcoming: upcoming,
    live: live,
    snapshots: snapshots,
    series: series,
    table: data.table, // the overall table at the last k
    tables: null, // every view at every k, once the tables endpoint answers
    tablesLoading: false,
    tablesWanted: false, // a table waits for them
    stats: stats,
    gameState: gameState,
    leagueGameState: leagueGameStateOf(data.game_state.league),
    records: data.records,
    rounds: rounds,
    gamesPerTeam: ids.length > 1 ? (ids.length - 1) * 2 : rounds,
    zones: data.zones || [],
    hasHt: played.some(function (m) {
      return m.hth !== null && m.hth !== undefined;
    }),
  };
}

/* How often the half-time leader won, drew or lost, and goals by half; null without. */
function leagueGameStateOf(row) {
  if (!row) return null;
  var g = named(GAME_STATE_LEAGUE_COLUMNS, row);
  return {
    games: g.games,
    leaderWon: g.leader_won,
    leaderDrew: g.leader_drew,
    leaderLost: g.leader_lost,
    levelAtHt: g.level_at_ht,
    firstHalfGoals: g.first_half_goals,
    secondHalfGoals: g.second_half_goals,
  };
}

/*
 * The table in `view` at matchweek k: rows {id, pos, p, w, d, l, gf, ga, gd, pts, form}
 * in position order, form as [{r, match}] (the half-time view's at the half-time score).
 * Null until the tables endpoint has answered, except the overall table at the last k.
 */
export function standings(k, view) {
  var model = state.model;
  var raw =
    view === "overall" && k === lastIndex()
      ? model.table
      : model.tables
        ? model.tables[view][k]
        : null;
  if (!raw) return null;
  return raw.map(function (row, i) {
    var id = row[0];
    return {
      id: id,
      pos: i + 1,
      p: row[1],
      w: row[2],
      d: row[3],
      l: row[4],
      gf: row[5],
      ga: row[6],
      gd: row[5] - row[6],
      pts: row[7],
      form: row[8].map(function (index) {
        var match = model.matches[index];
        if (view === "ht")
          match = Object.assign({}, match, { hg: match.hth, ag: match.hta });
        return { r: resultOf(match, id).r, match: match };
      }),
    };
  });
}

export function currentTable() {
  return standings(lastIndex(), "overall");
}

/* A team's season: its results (oldest first) and upcoming games, and its stats. */
export function teamSeason(id) {
  var model = state.model;
  var results = model.played
    .filter(function (m) {
      return m.home === id || m.away === id;
    })
    .map(function (m) {
      return Object.assign(resultOf(m, id), { match: m });
    });
  var s = model.stats.get(id) || {};
  return {
    results: results,
    homeGames: results.filter(function (r) {
      return r.home;
    }).length,
    awayGames: results.filter(function (r) {
      return !r.home;
    }).length,
    ppg: s.ppg || 0,
    homePpg: s.home_ppg || 0,
    awayPpg: s.away_ppg || 0,
    cleanSheets: s.clean_sheets || 0,
    failedToScore: s.failed_to_score || 0,
    streak: streakLabel(s),
    upcoming: model.upcoming.filter(function (m) {
      return m.home === id || m.away === id;
    }),
  };
}

var LAST_RESULT = {
  W: "Won last time out",
  D: "Drew last time out",
  L: "Lost last time out",
};

/* The streak badge: its words and tone from the team's streak kind and length. */
function streakLabel(s) {
  var n = s.streak_n;
  switch (s.streak_kind) {
    case "won_run":
      return { tone: "w", text: "Won " + n + " in a row" };
    case "unbeaten":
      return { tone: "w", text: "Unbeaten in " + n };
    case "lost_run":
      return { tone: "l", text: "Lost " + n + " in a row" };
    case "winless":
      return { tone: "l", text: "Winless in " + n };
    case "last_result":
      return {
        tone: s.last_result.toLowerCase(),
        text: LAST_RESULT[s.last_result],
      };
    default:
      return null;
  }
}

/* A team's half-time record: W/D/L after leading, level and behind, and goals by half. */
export function gameStateOf(id) {
  var g = state.model.gameState.get(id);
  var rec = function (side) {
    return g
      ? {
          W: g[side + "_w"],
          D: g[side + "_d"],
          L: g[side + "_l"],
          n: g[side + "_n"],
        }
      : { W: 0, D: 0, L: 0, n: 0 };
  };
  return {
    games: g ? g.games : 0,
    lead: rec("lead"),
    level: rec("level"),
    behind: rec("behind"),
    pointsWonFromBehind: g ? g.points_won_from_behind : 0,
    pointsDroppedFromLead: g ? g.points_dropped_from_lead : 0,
    goals: {
      for1: g ? g.goals_for_1 : 0,
      for2: g ? g.goals_for_2 : 0,
      against1: g ? g.goals_against_1 : 0,
      against2: g ? g.goals_against_2 : 0,
    },
  };
}

export function zoneFor(pos) {
  var zones = state.model.zones;
  for (var i = 0; i < zones.length; i++) {
    if (pos >= zones[i].from && pos <= zones[i].to) return zones[i];
  }
  return null;
}

export function lastIndex() {
  return state.model.snapshots.length - 1;
}
