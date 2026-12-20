/*
 * The JavaScript half of the marts parity check (manage.py check_marts_parity).
 *
 *   TZ=Europe/London node scripts/parity/compare.js <in.json> <out.json>
 *
 * <in.json> is {"league_seasons": [{league, season, old, new, tables}]}: today's season payload
 * (old), the marts' embedded payload (new) and the marts' season_tables (tables: every view's
 * table at every k). For each, this
 * computes today's facts from the old payload with the page's own code (season_facts.js and
 * football_models.js, loaded unchanged) and compares them with the facts the new payload carries:
 * matchweeks, every view's table at every k, the embedded last table, the race series, each match's matchweek, team stats
 * and streaks, the season records and half-time game state. It writes
 * {"results": [{league, season, differences: ["table view=overall k=1: pos 7 Málaga vs Mallorca", ...]}]}.
 *
 * Node 18, no packages. TZ must be Europe/London: matchweek cutoffs are the end of a London day.
 */
"use strict";

var fs = require("fs");
var path = require("path");

var JS = path.join(
  __dirname,
  "..",
  "..",
  "beara_bones",
  "data",
  "static",
  "data",
  "js",
);
var Facts = require(path.join(JS, "season_facts.js"));
var Models = require(path.join(JS, "football_models.js"));

var PALETTE = ["#000000"];
var VIEWS = ["overall", "home", "away", "form", "ht"];
var TABLE_FIELDS = ["p", "w", "d", "l", "gf", "ga", "pts"];
var STAT_FIELDS = [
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
];
var GAME_STATE_TEAM = [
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
var GAME_STATE_LEAGUE = [
  "games",
  "leader_won",
  "leader_drew",
  "leader_lost",
  "level_at_ht",
  "first_half_goals",
  "second_half_goals",
];

function same(a, b) {
  if (typeof a === "number" && typeof b === "number") {
    return Math.abs(a - b) <= 1e-9;
  }
  return a === b;
}

function show(value) {
  return typeof value === "string" ? value : JSON.stringify(value);
}

/* The streak label the page shows, from the new payload's streak columns. */
function streakText(kind, n, last) {
  if (kind === null || kind === undefined) return null;
  if (kind === "won_run") return "Won " + n + " in a row";
  if (kind === "unbeaten") return "Unbeaten in " + n;
  if (kind === "lost_run") return "Lost " + n + " in a row";
  if (kind === "winless") return "Winless in " + n;
  return {
    W: "Won last time out",
    D: "Drew last time out",
    L: "Lost last time out",
  }[last];
}

function compareSeason(item) {
  var differences = [];
  var diff = function (text) {
    differences.push(text);
  };
  var old = item.old;
  var neu = item.new;
  var model = Facts.buildModel(old, PALETTE);
  var name = function (id) {
    var team = model.teams.get(id);
    return team ? team.name : String(id);
  };
  var matchId = function (m) {
    return neu.matches[m] ? neu.matches[m].id : "m" + m;
  };

  // Matchweeks.
  var snaps = model.snapshots;
  if (snaps.length !== neu.snapshots.length) {
    diff(
      "snapshots: " +
        snaps.length +
        " vs " +
        neu.snapshots.length +
        " matchweeks",
    );
  }
  var ks = Math.min(snaps.length, neu.snapshots.length);
  for (var k = 0; k < ks; k++) {
    var s = snaps[k];
    var ns = neu.snapshots[k];
    var mine = [
      s.label,
      s.short === undefined ? null : s.short,
      s.round,
      s.cutoff.toISOString(),
      s.count,
    ];
    var theirs = [ns[0], ns[1], ns[2], new Date(ns[3]).toISOString(), ns[4]];
    var labels = ["label", "short", "round", "cutoff", "count"];
    for (var i = 0; i < mine.length; i++) {
      if (!same(mine[i], theirs[i])) {
        diff(
          "snapshot k=" +
            k +
            ": " +
            labels[i] +
            " " +
            show(mine[i]) +
            " vs " +
            show(theirs[i]),
        );
        break;
      }
    }
  }

  // One table, today's rows against the marts' rows: the first differing position, if any.
  var compareTable = function (rows, theirs, where) {
    if (rows.length !== theirs.length) {
      diff(where + rows.length + " vs " + theirs.length + " rows");
      return;
    }
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var their = theirs[i];
      var at = where + "pos " + (i + 1) + " ";
      if (row.id !== their[0]) {
        diff(at + name(row.id) + " vs " + name(their[0]));
        return;
      }
      var bad = TABLE_FIELDS.findIndex(function (f, j) {
        return row[f] !== their[j + 1];
      });
      if (bad >= 0) {
        var f = TABLE_FIELDS[bad];
        diff(
          at + name(row.id) + " " + f + " " + row[f] + " vs " + their[bad + 1],
        );
        return;
      }
      var form = row.form.slice(-5).map(function (g) {
        return g.match.id;
      });
      var theirForm = their[8].map(matchId);
      if (show(form) !== show(theirForm)) {
        diff(
          at + name(row.id) + " form " + show(form) + " vs " + show(theirForm),
        );
        return;
      }
    }
  };

  // Every view's table at every k (season_tables), and the embedded table at the last k.
  VIEWS.forEach(function (view) {
    var byK = item.tables[view];
    if (byK.length !== snaps.length) {
      diff(
        "table view=" +
          view +
          ": " +
          snaps.length +
          " vs " +
          byK.length +
          " matchweeks",
      );
    }
    for (var k = 0; k < Math.min(snaps.length, byK.length); k++) {
      compareTable(
        Facts.tableAt(model, k, view),
        byK[k],
        "table view=" + view + " k=" + k + ": ",
      );
    }
  });
  var last = snaps.length - 1;
  compareTable(
    Facts.tableAt(model, last, "overall"),
    neu.table,
    "embedded table k=" + last + ": ",
  );

  // The race series: position, points and goal difference after every matchweek.
  var seriesIds = neu.series.map(function (r) {
    return r[0];
  });
  if (show(seriesIds) !== show(model.ids)) {
    diff("series: teams " + show(model.ids) + " vs " + show(seriesIds));
  }
  neu.series.forEach(function (their) {
    var id = their[0];
    var series = model.series[id];
    if (!series) {
      diff("series " + id + ": not a team today");
      return;
    }
    var labels = ["pos", "pts", "gd"];
    var mine = [series.pos, series.pts, series.gd];
    for (var i = 0; i < 3; i++) {
      if (show(mine[i]) !== show(their[i + 1])) {
        var k = 0;
        while (k < mine[i].length && mine[i][k] === their[i + 1][k]) k++;
        diff(
          "series " +
            name(id) +
            " k=" +
            k +
            ": " +
            labels[i] +
            " " +
            show(mine[i][k]) +
            " vs " +
            show(their[i + 1][k]),
        );
        return;
      }
    }
  });

  // The matchweek that first counts each match (the series' games per window).
  var firstK = {};
  model.ids.forEach(function (id) {
    model.series[id].games.forEach(function (games, k) {
      games.forEach(function (m) {
        firstK[m.id] = k;
      });
    });
  });
  neu.matches.forEach(function (m) {
    var mine = firstK[m.id] === undefined ? null : firstK[m.id];
    if (mine !== m.k) {
      diff("match " + m.id + ": k " + show(mine) + " vs " + show(m.k));
    }
  });

  // Team stats, streaks and the runs behind the records.
  var records = Facts.seasonRecords(model);
  var runs = {};
  records.runs.forEach(function (r) {
    runs[r.id] = r;
  });
  var order = neu.team_stats.map(function (r) {
    return r[0];
  });
  if (show(order) !== show(model.ids)) {
    diff("team stats: teams " + show(model.ids) + " vs " + show(order));
  }
  neu.team_stats.forEach(function (their) {
    var id = their[0];
    if (!model.teams.has(id)) {
      diff("team stats " + id + ": not a team today");
      return;
    }
    var stats = Facts.teamStats(model, id);
    var run = runs[id];
    var mine = [
      stats.results.length,
      stats.ppg,
      stats.homePpg,
      stats.awayPpg,
      run.formPpg,
      stats.cleanSheets,
      stats.failedToScore,
      run.gf,
      run.ga,
      run.win,
      run.unbeaten,
    ];
    for (var i = 0; i < mine.length; i++) {
      if (!same(mine[i], their[i + 1])) {
        diff(
          "team stats " +
            name(id) +
            ": " +
            STAT_FIELDS[i] +
            " " +
            mine[i] +
            " vs " +
            their[i + 1],
        );
        return;
      }
    }
    var streak = stats.streak ? stats.streak.text : null;
    var theirStreak = streakText(their[12], their[13], their[14]);
    if (streak !== theirStreak) {
      diff(
        "team stats " +
          name(id) +
          ": streak " +
          show(streak) +
          " vs " +
          show(theirStreak),
      );
    }
  });

  // The season records, selected as renderRecords (season.js) selects them.
  var mineRecords = [];
  if (model.played.length) {
    var top = function (key, asc) {
      return records.runs.slice().sort(function (a, b) {
        return asc ? a[key] - b[key] : b[key] - a[key];
      })[0];
    };
    var b = records.biggest;
    var g = records.goalfest;
    mineRecords.push(["biggest_win", b.id, null, Math.abs(b.hg - b.ag)]);
    mineRecords.push(["goal_fest", g.id, null, g.hg + g.ag]);
    [
      ["longest_winning_run", "win"],
      ["longest_unbeaten_run", "unbeaten"],
      ["form_team", "formPpg"],
      ["most_goals", "gf"],
      ["meanest_defence", "ga", true],
      ["most_clean_sheets", "clean"],
      ["fortress", "homePpg"],
      ["best_travellers", "awayPpg"],
    ].forEach(function (spec) {
      var r = top(spec[1], spec[2]);
      mineRecords.push([spec[0], null, r.id, r[spec[1]]]);
    });
  }
  var theirRecords = neu.records.map(function (r) {
    return [r[0], r[1] === null ? null : matchId(r[1]), r[2], r[3]];
  });
  if (mineRecords.length !== theirRecords.length) {
    diff(
      "records: " +
        mineRecords.length +
        " vs " +
        theirRecords.length +
        " records",
    );
  }
  for (var i = 0; i < Math.min(mineRecords.length, theirRecords.length); i++) {
    var mine = mineRecords[i];
    var theirs = theirRecords[i];
    var label = function (r) {
      return r[1] !== null ? "match " + r[1] : name(r[2]);
    };
    if (
      mine[0] !== theirs[0] ||
      mine[1] !== theirs[1] ||
      mine[2] !== theirs[2] ||
      !same(mine[3], theirs[3])
    ) {
      diff(
        "records " +
          mine[0] +
          ": " +
          label(mine) +
          " " +
          mine[3] +
          " vs " +
          (theirs[0] === mine[0] ? "" : theirs[0] + " ") +
          label(theirs) +
          " " +
          theirs[3],
      );
    }
  }

  // Half-time game state, as the page draws it (only when the season has half-time scores).
  if (model.hasHt) {
    var gs = neu.game_state;
    var league = Models.leagueGameState(model.played);
    var mineLeague = [
      league.games,
      league.leaderWon,
      league.leaderDrew,
      league.leaderLost,
      league.levelAtHt,
      league.firstHalfGoals,
      league.secondHalfGoals,
    ];
    var theirLeague = gs.league || [];
    for (var i = 0; i < mineLeague.length; i++) {
      if (mineLeague[i] !== theirLeague[i]) {
        diff(
          "game state league: " +
            GAME_STATE_LEAGUE[i] +
            " " +
            mineLeague[i] +
            " vs " +
            show(theirLeague[i]),
        );
        break;
      }
    }
    var theirTeams = {};
    gs.teams.forEach(function (r) {
      theirTeams[r[0]] = r;
    });
    model.ids.forEach(function (id) {
      var t = Models.teamGameState(model.played, id);
      var mine = [
        t.games,
        t.lead.W,
        t.lead.D,
        t.lead.L,
        t.lead.n,
        t.level.W,
        t.level.D,
        t.level.L,
        t.level.n,
        t.behind.W,
        t.behind.D,
        t.behind.L,
        t.behind.n,
        t.pointsWonFromBehind,
        t.pointsDroppedFromLead,
        t.goals.for1,
        t.goals.for2,
        t.goals.against1,
        t.goals.against2,
      ];
      var theirs = theirTeams[id];
      if (!theirs) {
        diff("game state " + name(id) + ": missing");
        return;
      }
      for (var i = 0; i < mine.length; i++) {
        if (mine[i] !== theirs[i + 1]) {
          diff(
            "game state " +
              name(id) +
              ": " +
              GAME_STATE_TEAM[i] +
              " " +
              mine[i] +
              " vs " +
              theirs[i + 1],
          );
          return;
        }
      }
    });
  }
  return differences;
}

function main(argv) {
  if (argv.length !== 2) {
    process.stderr.write("usage: node compare.js <in.json> <out.json>\n");
    return 2;
  }
  var input = JSON.parse(fs.readFileSync(argv[0], "utf8"));
  var results = input.league_seasons.map(function (item) {
    var differences;
    try {
      differences = compareSeason(item);
    } catch (err) {
      differences = [
        "compare failed: " +
          (err && err.stack ? err.stack.split("\n")[0] : err),
      ];
    }
    return {
      league: item.league,
      season: item.season,
      differences: differences,
    };
  });
  fs.writeFileSync(argv[1], JSON.stringify({ results: results }));
  return 0;
}

process.exitCode = main(process.argv.slice(2));
