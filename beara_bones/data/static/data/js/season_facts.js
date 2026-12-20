/*
 * The deterministic half of the data page: the season model, matchweek snapshots, league
 * tables in every view, team stats, streaks and season records. Moved here unchanged from
 * season.js, which draws them, so that the same code can run under Node for a parity check.
 *
 * Pure functions over the season payload, no DOM. Exposed as window.SeasonFacts (or
 * module.exports under Node).
 */
(function (global) {
  "use strict";

  var DAY = 86400000;

  function resultOf(match, teamId) {
    var gf = match.home === teamId ? match.hg : match.ag;
    var ga = match.home === teamId ? match.ag : match.hg;
    return {
      gf: gf,
      ga: ga,
      r: gf > ga ? "W" : gf === ga ? "D" : "L",
      home: match.home === teamId,
    };
  }

  function buildModel(data, palette) {
    var teams = new Map();
    data.teams.forEach(function (t, i) {
      teams.set(
        t.id,
        Object.assign({}, t, { color: palette[(i * 7) % palette.length] }),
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

    var snapshots = buildSnapshots(played, data.total_rounds);
    var ids = Array.from(teams.keys());
    var series = {};
    ids.forEach(function (id) {
      series[id] = { pts: [0], pos: [null], gd: [0], games: [[]] };
    });

    // Walk the season once, recording each team's points and position after every snapshot.
    var totals = {};
    ids.forEach(function (id) {
      totals[id] = { id: id, pts: 0, gd: 0, gf: 0 };
    });
    var cursor = 0;
    snapshots.forEach(function (snap, k) {
      if (k === 0) return;
      var windowGames = {};
      while (cursor < played.length && played[cursor].when <= snap.cutoff) {
        var m = played[cursor++];
        [m.home, m.away].forEach(function (id) {
          var res = resultOf(m, id);
          var t = totals[id];
          t.pts += res.r === "W" ? 3 : res.r === "D" ? 1 : 0;
          t.gd += res.gf - res.ga;
          t.gf += res.gf;
          (windowGames[id] = windowGames[id] || []).push(m);
        });
      }
      snap.count = cursor;
      var order = ids.slice().sort(function (a, b) {
        return compareTotals(totals[a], totals[b], teams);
      });
      order.forEach(function (id, i) {
        var s = series[id];
        s.pts.push(totals[id].pts);
        s.gd.push(totals[id].gd);
        s.pos.push(i + 1);
        s.games.push(windowGames[id] || []);
      });
    });
    snapshots[0].count = 0;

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
      rounds: rounds,
      gamesPerTeam: ids.length > 1 ? (ids.length - 1) * 2 : rounds,
      zones: data.zones || [],
      hasHt: played.some(function (m) {
        return m.hth !== null && m.hth !== undefined;
      }),
    };
  }

  function compareTotals(a, b, teams) {
    return (
      b.pts - a.pts ||
      b.gd - a.gd ||
      b.gf - a.gf ||
      teams.get(a.id).name.localeCompare(teams.get(b.id).name)
    );
  }

  /*
   * Snapshots are the "matchweeks" the scrubber steps through. For numbered rounds, a
   * round's snapshot closes when the bulk of its games are done (games played more than a
   * few days after the round's median date are rearranged fixtures and land in a later
   * snapshot, as they would in the real table). Without round numbers, weeks are used.
   */
  function buildSnapshots(played, totalRounds) {
    var snaps = [{ label: "Start", round: 0, cutoff: new Date(0) }];
    if (!played.length) return snaps;
    var byRound = new Map();
    var numbered = 0;
    played.forEach(function (m) {
      if (m.round === null || m.round === undefined) return;
      numbered++;
      if (!byRound.has(m.round)) byRound.set(m.round, []);
      byRound.get(m.round).push(m.when);
    });
    var last = played[played.length - 1].when;
    if (numbered >= played.length * 0.8) {
      var prev = new Date(0);
      Array.from(byRound.keys())
        .sort(function (a, b) {
          return a - b;
        })
        .forEach(function (round) {
          var dates = byRound.get(round).sort(function (a, b) {
            return a - b;
          });
          var median = dates[Math.floor(dates.length / 2)];
          var inWindow = dates.filter(function (d) {
            return d - median <= 5 * DAY;
          });
          var cutoff = new Date(Math.max(inWindow[inWindow.length - 1], prev));
          // Round dates are fixed to the end of that day so same-day kick-offs all count.
          cutoff.setHours(23, 59, 59, 999);
          snaps.push({
            label: "Matchweek " + round,
            short: "MW" + round,
            round: round,
            cutoff: cutoff,
          });
          prev = cutoff;
        });
    } else {
      var start = new Date(played[0].when);
      start.setHours(23, 59, 59, 999);
      for (
        var week = 1, c = start;
        c - DAY * 7 < last;
        week++, c = new Date(c.getTime() + 7 * DAY)
      ) {
        snaps.push({
          label: "Week " + week,
          short: "W" + week,
          round: week,
          cutoff: c,
        });
      }
    }
    var final = snaps[snaps.length - 1];
    if (final.cutoff < last) final.cutoff = last;
    return snaps;
  }

  /* A league table at snapshot k. view: overall | home | away | form (last six games). */
  function tableAt(model, k, view) {
    var cutoff = model.snapshots[k].cutoff;
    var rows = new Map();
    model.ids.forEach(function (id) {
      rows.set(id, {
        id: id,
        p: 0,
        w: 0,
        d: 0,
        l: 0,
        gf: 0,
        ga: 0,
        pts: 0,
        gd: 0,
        form: [],
      });
    });
    var games = model.played.slice(0, model.snapshots[k].count);
    if (view === "ht") {
      // The table as if every game had stopped at half time.
      games = games
        .filter(function (m) {
          return m.hth !== null && m.hth !== undefined;
        })
        .map(function (m) {
          return Object.assign({}, m, { hg: m.hth, ag: m.hta });
        });
      view = "overall";
    }
    if (view === "form") {
      var lastSix = {};
      for (var i = games.length - 1; i >= 0; i--) {
        var g = games[i];
        [g.home, g.away].forEach(function (id) {
          lastSix[id] = lastSix[id] || [];
          if (lastSix[id].length < 6) lastSix[id].unshift(g);
        });
      }
      model.ids.forEach(function (id) {
        (lastSix[id] || []).forEach(function (m) {
          addResult(rows.get(id), m, id);
        });
      });
    } else {
      games.forEach(function (m) {
        if (view !== "away") addResult(rows.get(m.home), m, m.home);
        if (view !== "home") addResult(rows.get(m.away), m, m.away);
      });
    }
    var list = Array.from(rows.values());
    list.forEach(function (r) {
      r.gd = r.gf - r.ga;
    });
    list.sort(function (a, b) {
      return compareTotals(a, b, model.teams);
    });
    list.forEach(function (r, i) {
      r.pos = i + 1;
    });
    return list;
  }

  function addResult(row, match, teamId) {
    var res = resultOf(match, teamId);
    row.p++;
    row.gf += res.gf;
    row.ga += res.ga;
    if (res.r === "W") {
      row.w++;
      row.pts += 3;
    } else if (res.r === "D") {
      row.d++;
      row.pts += 1;
    } else row.l++;
    row.form.push({ r: res.r, match: match });
  }

  function teamStats(model, id) {
    var games = model.played.filter(function (m) {
      return m.home === id || m.away === id;
    });
    var results = games.map(function (m) {
      return Object.assign(resultOf(m, id), { match: m });
    });
    var home = results.filter(function (r) {
      return r.home;
    });
    var away = results.filter(function (r) {
      return !r.home;
    });
    var ppg = function (list) {
      if (!list.length) return 0;
      return (
        list.reduce(function (s, r) {
          return s + (r.r === "W" ? 3 : r.r === "D" ? 1 : 0);
        }, 0) / list.length
      );
    };
    return {
      results: results,
      home: home,
      away: away,
      ppg: ppg(results),
      homePpg: ppg(home),
      awayPpg: ppg(away),
      cleanSheets: results.filter(function (r) {
        return r.ga === 0;
      }).length,
      failedToScore: results.filter(function (r) {
        return r.gf === 0;
      }).length,
      streak: currentStreak(results),
      upcoming: model.upcoming.filter(function (m) {
        return m.home === id || m.away === id;
      }),
    };
  }

  function currentStreak(results) {
    if (!results.length) return null;
    var lastR = results[results.length - 1].r;
    var same = 0,
      unbeaten = 0,
      winless = 0;
    for (var i = results.length - 1; i >= 0 && results[i].r === lastR; i--)
      same++;
    for (i = results.length - 1; i >= 0 && results[i].r !== "L"; i--)
      unbeaten++;
    for (i = results.length - 1; i >= 0 && results[i].r !== "W"; i--) winless++;
    if (lastR === "W" && same >= 2)
      return { tone: "w", text: "Won " + same + " in a row" };
    if (unbeaten >= 4) return { tone: "w", text: "Unbeaten in " + unbeaten };
    if (lastR === "L" && same >= 2)
      return { tone: "l", text: "Lost " + same + " in a row" };
    if (winless >= 4) return { tone: "l", text: "Winless in " + winless };
    var labels = {
      W: "Won last time out",
      D: "Drew last time out",
      L: "Lost last time out",
    };
    return { tone: lastR.toLowerCase(), text: labels[lastR] };
  }

  /* The computing half of the season records: the biggest win, the goal-fest and each
     team's runs. The page draws them (renderRecords in season.js). */
  function seasonRecords(model) {
    var games = model.played;
    var biggest = games.slice().sort(function (a, b) {
      return (
        Math.abs(b.hg - b.ag) - Math.abs(a.hg - a.ag) ||
        b.hg + b.ag - (a.hg + a.ag)
      );
    })[0];
    var goalfest = games.slice().sort(function (a, b) {
      return b.hg + b.ag - (a.hg + a.ag);
    })[0];

    var runs = model.ids.map(function (id) {
      var results = teamStats(model, id).results;
      var best = { win: 0, unbeaten: 0 },
        cur = { win: 0, unbeaten: 0 };
      results.forEach(function (r) {
        cur.win = r.r === "W" ? cur.win + 1 : 0;
        cur.unbeaten = r.r !== "L" ? cur.unbeaten + 1 : 0;
        best.win = Math.max(best.win, cur.win);
        best.unbeaten = Math.max(best.unbeaten, cur.unbeaten);
      });
      var home = results.filter(function (r) {
        return r.home;
      });
      var away = results.filter(function (r) {
        return !r.home;
      });
      var ppg = function (l) {
        return l.length
          ? l.reduce(function (s, r) {
              return s + (r.r === "W" ? 3 : r.r === "D" ? 1 : 0);
            }, 0) / l.length
          : 0;
      };
      return {
        id: id,
        win: best.win,
        unbeaten: best.unbeaten,
        clean: results.filter(function (r) {
          return r.ga === 0;
        }).length,
        gf: results.reduce(function (s, r) {
          return s + r.gf;
        }, 0),
        ga: results.reduce(function (s, r) {
          return s + r.ga;
        }, 0),
        homePpg: ppg(home),
        awayPpg: ppg(away),
        formPpg: ppg(results.slice(-6)),
      };
    });
    return { biggest: biggest, goalfest: goalfest, runs: runs };
  }

  var api = {
    DAY: DAY,
    buildModel: buildModel,
    compareTotals: compareTotals,
    buildSnapshots: buildSnapshots,
    tableAt: tableAt,
    addResult: addResult,
    resultOf: resultOf,
    teamStats: teamStats,
    currentStreak: currentStreak,
    seasonRecords: seasonRecords,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else global.SeasonFacts = api;
})(typeof window !== "undefined" ? window : this);
