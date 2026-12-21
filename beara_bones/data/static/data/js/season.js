/*
 * Football page: an animated season race, a table you can scrub through time, a team
 * spotlight with form, fixtures and head-to-head, plus a results grid, an attack/defence
 * scatter and season records.
 *
 * Every football fact arrives precomputed (the dbt marts, served by
 * data/serving_payload.py, whose docstring is the full contract). This file only reshapes
 * and draws them; football_models.js adds the projection. The season payload:
 *   teams, matches (each with k, the matchweek that first counts it), zones, total_rounds;
 *   snapshots  [label, short, round, cutoff, count] per matchweek k (0 = Start);
 *   table      the overall table at the last k: [team, p, w, d, l, gf, ga, pts, [m...]],
 *              rows in position order, form as its last five games (indexes into matches);
 *   series     [team, [pos], [pts], [gd]] per team, each list indexed by k;
 *   team_stats TEAM_STATS_COLUMNS per team; records [record, m, team, value] in display
 *              order; game_state {teams: GAME_STATE_TEAM_COLUMNS rows, league: row|null}.
 * The tables at earlier matchweeks and the home, away, form and half-time views come from
 * the tables endpoint ({view: [table per k]}), fetched once right after the first render.
 *
 * No libraries: plain SVG and DOM. Team names come from data, so text is only ever set
 * with textContent (the el() helper), never innerHTML.
 */
(function () {
  "use strict";

  var root = document.getElementById("fd");
  if (!root) return;

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DAY = 86400000;
  var REDUCED_MOTION = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;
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
  var MS_PER_ROUND = REDUCED_MOTION ? 700 : 420;

  var state = {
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
    focus: null,
    playing: false,
    h2hOpponent: null,
    projection: null, // FootballModels output for this season, filled after first paint
    elo: null, // {league, data} from the Elo API
  };

  // ---------------------------------------------------------------- helpers

  function el(tag, attrs) {
    var node = document.createElement(tag);
    setAttrs(node, attrs);
    for (var i = 2; i < arguments.length; i++) append(node, arguments[i]);
    return node;
  }

  function svg(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    setAttrs(node, attrs);
    for (var i = 2; i < arguments.length; i++) append(node, arguments[i]);
    return node;
  }

  function setAttrs(node, attrs) {
    if (!attrs) return;
    Object.keys(attrs).forEach(function (key) {
      var value = attrs[key];
      if (value === null || value === undefined || value === false) return;
      if (key === "text") node.textContent = value;
      else if (key === "class") node.setAttribute("class", value);
      else if (key.slice(0, 2) === "on")
        node.addEventListener(key.slice(2), value);
      else if (key === "style") Object.assign(node.style, value);
      else node.setAttribute(key, value === true ? "" : value);
    });
  }

  function append(node, child) {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child))
      child.forEach(function (c) {
        append(node, c);
      });
    else
      node.appendChild(
        typeof child === "object"
          ? child
          : document.createTextNode(String(child)),
      );
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
    return node;
  }

  function ordinal(n) {
    var s = ["th", "st", "nd", "rd"],
      v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function signed(n) {
    return n > 0 ? "+" + n : String(n);
  }

  function fmt(n, digits) {
    return n.toFixed(digits === undefined ? 2 : digits);
  }

  var dateFmt = new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
  });
  var longDateFmt = new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
  var timeFmt = new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
  var yearDateFmt = new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  function relativeDays(date) {
    var today = new Date();
    today.setHours(0, 0, 0, 0);
    var d = new Date(date);
    d.setHours(0, 0, 0, 0);
    var days = Math.round((d - today) / DAY);
    if (days === 0) return "Today";
    if (days === 1) return "Tomorrow";
    if (days > 1 && days < 14) return "In " + days + " days";
    if (days >= 14) return "In " + Math.round(days / 7) + " weeks";
    return dateFmt.format(date);
  }

  function crest(team, size, extraClass) {
    var img = el("img", {
      class: "fd-crest" + (extraClass ? " " + extraClass : ""),
      alt: "",
      width: size,
      height: size,
      loading: "lazy",
      decoding: "async",
    });
    // Crest URLs serve a 64 px copy; big ones (the spotlight) ask for the large size.
    if (team && team.crest) img.src = team.crest + (size > 40 ? "?s=lg" : "");
    else img.classList.add("fd-crest--none");
    return img;
  }

  function teamButton(team, label) {
    return el(
      "button",
      {
        type: "button",
        class: "fd-team-link",
        "data-team": team.id,
        title: "Open " + team.name,
      },
      crest(team, 20),
      el("span", { text: label || team.name }),
    );
  }

  function opponentOf(match, teamId) {
    return state.model.teams.get(
      match.home === teamId ? match.away : match.home,
    );
  }

  // ---------------------------------------------------------------- model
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

  function buildModel(data) {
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
  function standings(k, view) {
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

  function currentTable() {
    return standings(lastIndex(), "overall");
  }

  /*
   * Fetch every view's table at every k, once per season (a call while they are in or on
   * their way does nothing). A table that waited for them draws when they land. If they
   * can't be had, a table that waited falls back to the overall table as it stands (the one
   * the payload carries) and says so; the next table that needs them asks again.
   */
  function loadTables() {
    var model = state.model;
    if (model.tables || model.tablesLoading) return;
    var data = state.data;
    model.tablesLoading = true;
    var url =
      root.dataset.tablesUrl +
      "?league=" +
      encodeURIComponent(data.league.id) +
      "&season=" +
      encodeURIComponent(data.season.year);
    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (r) {
        return r.ok ? r.json() : Promise.reject(r.status);
      })
      .then(function (tables) {
        // Every view at every matchweek, or none.
        var complete = ["overall", "home", "away", "form", "ht"].every(
          function (view) {
            return (
              tables[view] && tables[view].length === model.snapshots.length
            );
          },
        );
        if (!complete) return Promise.reject("incomplete");
        model.tablesLoading = false;
        if (state.model !== model) return; // a season since switched away from
        model.tables = tables;
        if (model.tablesWanted) renderTable(false);
      })
      .catch(function () {
        model.tablesLoading = false;
        if (state.model !== model || !model.tablesWanted) return;
        tablesFallback();
      });
  }

  /* Back to the overall table at the last matchweek, the one the payload carries. */
  function tablesFallback() {
    pause();
    state.tableView = "overall";
    pressed(
      "[data-table-view]",
      document.querySelector('[data-table-view="overall"]'),
    );
    if (state.k !== lastIndex()) goTo(lastIndex(), false);
    else renderTable(false);
    if (window.Feedback)
      window.Feedback.toast(
        "Couldn't load the earlier tables; showing the table as it stands.",
        { variant: "warning" },
      );
  }

  /* A team's season: its results (oldest first) and upcoming games, and its stats. */
  function teamSeason(id) {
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
  function gameStateOf(id) {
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

  function zoneFor(pos) {
    var zones = state.model.zones;
    for (var i = 0; i < zones.length; i++) {
      if (pos >= zones[i].from && pos <= zones[i].to) return zones[i];
    }
    return null;
  }

  function lastIndex() {
    return state.model.snapshots.length - 1;
  }

  // ---------------------------------------------------------------- tooltip

  var tip = el("div", { class: "fd-tip", role: "tooltip", hidden: true });
  document.body.appendChild(tip);

  function showTip(content, x, y) {
    clear(tip);
    append(tip, content);
    tip.hidden = false;
    var rect = tip.getBoundingClientRect();
    var left = Math.min(x + 14, window.innerWidth - rect.width - 8);
    if (left < 8) left = 8;
    var top = y - rect.height - 12;
    if (top < 8) top = y + 18;
    tip.style.transform =
      "translate(" + Math.round(left) + "px," + Math.round(top) + "px)";
  }

  function hideTip() {
    tip.hidden = true;
  }

  function matchLine(match, teamId) {
    var res = resultOf(match, teamId);
    var opp = opponentOf(match, teamId);
    return el(
      "div",
      { class: "fd-tip-match" },
      el("span", {
        class: "fd-pill fd-pill--" + res.r.toLowerCase(),
        text: res.r,
      }),
      el("span", {
        text:
          res.gf + "–" + res.ga + " " + (res.home ? "vs " : "at ") + opp.name,
      }),
    );
  }

  // ---------------------------------------------------------------- KPIs

  function renderKpis() {
    var model = state.model;
    var box = clear(document.getElementById("fd-kpis"));
    var games = model.played;
    var goals = games.reduce(function (s, m) {
      return s + m.hg + m.ag;
    }, 0);
    var homeWins = games.filter(function (m) {
      return m.hg > m.ag;
    }).length;
    var draws = games.filter(function (m) {
      return m.hg === m.ag;
    }).length;
    var awayWins = games.length - homeWins - draws;
    var table = currentTable();
    var leader = table[0];
    var finished = !model.upcoming.length && !model.live.length;

    var snap = model.snapshots[lastIndex()];
    box.appendChild(
      kpi(
        finished ? "Season complete" : "Latest",
        finished ? "Full time" : snap.label,
        games.length + " of " + model.matches.length + " games played",
      ),
    );
    box.appendChild(
      kpi(
        "Goals",
        String(goals),
        games.length ? fmt(goals / games.length) + " per game" : "—",
      ),
    );

    var split = el(
      "div",
      { class: "fd-split", "aria-hidden": "true" },
      el("span", { class: "fd-split-home", style: { flexGrow: homeWins } }),
      el("span", { class: "fd-split-draw", style: { flexGrow: draws } }),
      el("span", { class: "fd-split-away", style: { flexGrow: awayWins } }),
    );
    var pct = function (n) {
      return games.length ? Math.round((n / games.length) * 100) + "%" : "—";
    };
    var resultsKpi = kpi(
      "Results",
      pct(homeWins) + " home wins",
      pct(draws) + " draws · " + pct(awayWins) + " away wins",
    );
    resultsKpi.appendChild(split);
    box.appendChild(resultsKpi);

    if (leader && leader.p) {
      var lead = table[1] ? leader.pts - table[1].pts : 0;
      var leaderTeam = model.teams.get(leader.id);
      var leaderKpi = kpi(
        finished ? "Champions" : "Top of the table",
        "",
        leader.pts +
          " pts" +
          (lead ? " · " + lead + " clear" : " · level on points"),
      );
      leaderKpi
        .querySelector(".fd-kpi-value")
        .appendChild(teamButton(leaderTeam));
      box.appendChild(leaderKpi);
    }

    var next = model.upcoming.find(function (m) {
      return m.when;
    });
    if (model.live.length) {
      box.appendChild(
        kpi(
          "Live now",
          model.live.length + (model.live.length === 1 ? " game" : " games"),
          "Scores update with the pipeline",
          "live",
        ),
      );
    } else if (next) {
      box.appendChild(
        kpi(
          "Next up",
          relativeDays(next.when),
          model.teams.get(next.home).short +
            " v " +
            model.teams.get(next.away).short +
            " · " +
            longDateFmt.format(next.when),
        ),
      );
    }
  }

  function kpi(label, value, note, variant) {
    return el(
      "li",
      { class: "fd-kpi" + (variant ? " fd-kpi--" + variant : "") },
      el("span", { class: "fd-kpi-label", text: label }),
      el("span", { class: "fd-kpi-value", text: value }),
      note ? el("span", { class: "fd-kpi-note", text: note }) : null,
    );
  }

  // ---------------------------------------------------------------- race chart

  var race = { svg: null, lines: new Map(), ends: new Map(), dims: null };

  function raceDims(container) {
    var width = Math.max(container.clientWidth, 320);
    var compact = width < 640;
    return {
      width: width,
      height: compact ? 380 : 500,
      m: {
        top: 16,
        right: compact ? 64 : 132,
        bottom: 34,
        left: compact ? 30 : 40,
      },
      compact: compact,
    };
  }

  function raceScales() {
    var model = state.model;
    var d = race.dims;
    var innerW = d.width - d.m.left - d.m.right;
    var innerH = d.height - d.m.top - d.m.bottom;
    // The axis ends at the last matchweek played, not the season's last round. Before
    // the first one, it spans the season ahead.
    var playedRounds = model.snapshots.length - 1;
    var maxRound = playedRounds >= 1 ? playedRounds : Math.max(model.rounds, 1);
    var x = function (k) {
      return d.m.left + (k / maxRound) * innerW;
    };
    var y;
    if (state.raceMode === "position") {
      var n = Math.max(model.ids.length, 2);
      y = function (pos) {
        return d.m.top + ((pos - 1) / (n - 1)) * innerH;
      };
    } else {
      var top = 0;
      model.ids.forEach(function (id) {
        var pts = model.series[id].pts;
        top = Math.max(top, pts[pts.length - 1]);
      });
      var yMax = Math.max(10, Math.ceil((top * 1.08) / 10) * 10);
      y = function (pts) {
        return d.m.top + innerH - (pts / yMax) * innerH;
      };
      y.max = yMax;
    }
    return { x: x, y: y, innerW: innerW, innerH: innerH, maxRound: maxRound };
  }

  function valueAt(id, k) {
    var s = state.model.series[id];
    if (state.raceMode === "position") return s.pos[Math.max(k, 1)] || s.pos[1];
    return s.pts[k];
  }

  function interpolated(id, t) {
    var lo = Math.floor(t),
      hi = Math.min(lo + 1, lastIndex()),
      f = t - lo;
    var a = valueAt(id, lo),
      b = valueAt(id, hi);
    return a + (b - a) * f;
  }

  function buildRace() {
    var container = clear(document.getElementById("fd-race-chart"));
    var model = state.model;
    race.dims = raceDims(container);
    race.lines = new Map();
    race.ends = new Map();
    var d = race.dims;
    var sc = raceScales();
    race.scales = sc;

    var root = svg("svg", {
      class: "fd-race-svg",
      viewBox: "0 0 " + d.width + " " + d.height,
      width: d.width,
      height: d.height,
      role: "img",
      "aria-label":
        "Points race: each team's cumulative points by matchweek. The league table below has the same data.",
    });
    race.svg = root;

    // Zone bands (position mode) and grid.
    var grid = svg("g", { class: "fd-race-grid" });
    if (state.raceMode === "position") {
      model.zones.forEach(function (z) {
        var y0 =
          sc.y(z.from) - sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
        var y1 = sc.y(z.to) + sc.innerH / Math.max(model.ids.length - 1, 1) / 2;
        grid.appendChild(
          svg("rect", {
            class: "fd-band fd-band--" + z.kind,
            x: d.m.left,
            width: sc.innerW,
            y: Math.max(y0, d.m.top - 6),
            height:
              Math.min(y1, d.m.top + sc.innerH + 6) - Math.max(y0, d.m.top - 6),
          }),
        );
      });
      [1, 5, 10, 15, 20].forEach(function (p) {
        if (p > model.ids.length) return;
        grid.appendChild(
          svg("text", {
            class: "fd-axis-label",
            x: d.m.left - 8,
            y: sc.y(p) + 4,
            "text-anchor": "end",
            text: p,
          }),
        );
      });
    } else {
      for (var v = 0; v <= sc.y.max; v += sc.y.max > 60 ? 20 : 10) {
        grid.appendChild(
          svg("line", {
            x1: d.m.left,
            x2: d.m.left + sc.innerW,
            y1: sc.y(v),
            y2: sc.y(v),
          }),
        );
        grid.appendChild(
          svg("text", {
            class: "fd-axis-label",
            x: d.m.left - 8,
            y: sc.y(v) + 4,
            "text-anchor": "end",
            text: v,
          }),
        );
      }
    }
    var step = sc.maxRound > 30 ? 5 : sc.maxRound > 12 ? 2 : 1;
    var ticks = [];
    for (var k = step; k <= sc.maxRound; k += step) {
      var tick = svg("text", {
        class: "fd-axis-label",
        x: sc.x(k),
        y: d.height - 12,
        "text-anchor": "middle",
        text: k,
      });
      ticks.push(tick);
      grid.appendChild(tick);
    }
    var axisTitle = svg("text", {
      class: "fd-axis-title",
      x: d.m.left,
      y: d.height - 12,
      "text-anchor": "start",
      text: d.compact ? "MW" : "Matchweek",
    });
    grid.appendChild(axisTitle);
    root.appendChild(grid);

    race.cursor = svg("line", {
      class: "fd-race-cursor",
      y1: d.m.top,
      y2: d.m.top + sc.innerH,
    });
    root.appendChild(race.cursor);

    var linesG = svg("g", { class: "fd-race-lines" });
    var endsG = svg("g", { class: "fd-race-ends" });
    model.ids.forEach(function (id) {
      var team = model.teams.get(id);
      var path = svg("path", {
        class: "fd-race-line",
        stroke: team.color,
        "data-team": id,
      });
      linesG.appendChild(path);
      race.lines.set(id, path);
      var g = svg("g", { class: "fd-race-end", "data-team": id });
      g.appendChild(svg("circle", { r: d.compact ? 8 : 10, fill: team.color }));
      if (team.crest) {
        var size = d.compact ? 13 : 16;
        g.appendChild(
          svg("image", {
            href: team.crest,
            width: size,
            height: size,
            x: -size / 2,
            y: -size / 2,
          }),
        );
      }
      g.appendChild(
        svg("text", {
          class: "fd-race-label",
          x: d.compact ? 13 : 16,
          y: 4,
          text: d.compact ? team.short : team.name,
        }),
      );
      endsG.appendChild(g);
      race.ends.set(id, g);
    });
    root.appendChild(linesG);
    root.appendChild(endsG);

    var hit = svg("rect", {
      class: "fd-race-hit",
      x: 0,
      y: 0,
      width: d.width,
      height: d.height,
    });
    hit.addEventListener("pointermove", onRaceHover);
    hit.addEventListener("pointerleave", function () {
      setFocus(null);
      hideTip();
      race.cursor.classList.remove("is-on");
    });
    hit.addEventListener("click", function () {
      if (state.focus) selectTeam(state.focus, true);
    });
    root.appendChild(hit);

    container.appendChild(root);
    dropTicksUnderTitle(ticks, axisTitle);
    drawRace(state.t);
    applyRaceHighlight();
  }

  // The axis title sits where the axis starts; drop the matchweek labels it would cover.
  // Measured once the chart is on the page (a hidden chart measures nothing and keeps all).
  function dropTicksUnderTitle(ticks, title) {
    var box = title.getBBox();
    if (!box.width) return;
    var titleEnd = box.x + box.width + 4;
    ticks.forEach(function (tick) {
      if (tick.getBBox().x < titleEnd) tick.remove();
    });
  }

  function pathFor(points, curved) {
    if (!points.length) return "";
    var dStr = "M" + points[0][0].toFixed(1) + "," + points[0][1].toFixed(1);
    for (var i = 1; i < points.length; i++) {
      var p = points[i],
        q = points[i - 1];
      if (curved) {
        var mx = (q[0] + p[0]) / 2;
        dStr +=
          "C" +
          mx.toFixed(1) +
          "," +
          q[1].toFixed(1) +
          " " +
          mx.toFixed(1) +
          "," +
          p[1].toFixed(1) +
          " " +
          p[0].toFixed(1) +
          "," +
          p[1].toFixed(1);
      } else {
        dStr += "L" + p[0].toFixed(1) + "," + p[1].toFixed(1);
      }
    }
    return dStr;
  }

  function drawRace(t) {
    if (!race.svg) return;
    var model = state.model;
    var sc = race.scales;
    var d = race.dims;
    var positionMode = state.raceMode === "position";
    var start = positionMode ? 1 : 0;
    var labels = [];
    model.ids.forEach(function (id) {
      var pts = [];
      var whole = Math.floor(t);
      for (var k = start; k <= whole; k++)
        pts.push([sc.x(k), sc.y(valueAt(id, k))]);
      if (t > whole && t >= start)
        pts.push([sc.x(t), sc.y(interpolated(id, t))]);
      if (!pts.length) pts.push([sc.x(start), sc.y(valueAt(id, start))]);
      race.lines.get(id).setAttribute("d", pathFor(pts, positionMode));
      var end = pts[pts.length - 1];
      labels.push({ id: id, x: end[0], y: end[1] });
    });
    // Nudge labels apart so they never overlap; the markers themselves stay on their lines.
    labels.sort(function (a, b) {
      return a.y - b.y;
    });
    var gap = d.compact ? 12 : 15;
    for (var i = 1; i < labels.length; i++) {
      labels[i].ly = Math.max(
        labels[i].y,
        (labels[i - 1].ly || labels[i - 1].y) + gap,
      );
    }
    if (labels.length) labels[0].ly = labels[0].y;
    var overflow =
      (labels.length ? labels[labels.length - 1].ly : 0) -
      (d.height - d.m.bottom);
    if (overflow > 0)
      labels.forEach(function (l) {
        l.ly -= overflow;
      });
    labels.forEach(function (l) {
      var g = race.ends.get(l.id);
      g.setAttribute(
        "transform",
        "translate(" + l.x.toFixed(1) + "," + l.y.toFixed(1) + ")",
      );
      g.lastChild.setAttribute("y", (l.ly - l.y + 4).toFixed(1));
    });
  }

  function onRaceHover(event) {
    var model = state.model;
    var sc = race.scales;
    var rect = race.svg.getBoundingClientRect();
    var px = ((event.clientX - rect.left) / rect.width) * race.dims.width;
    var py = ((event.clientY - rect.top) / rect.height) * race.dims.height;
    var k = Math.round(((px - race.dims.m.left) / sc.innerW) * sc.maxRound);
    var start = state.raceMode === "position" ? 1 : 0;
    k = Math.max(start, Math.min(k, Math.floor(state.t)));
    var best = null,
      bestDist = Infinity;
    model.ids.forEach(function (id) {
      if (!inGroup(id)) return;
      var dist = Math.abs(sc.y(valueAt(id, k)) - py);
      if (dist < bestDist) {
        bestDist = dist;
        best = id;
      }
    });
    if (best === null || bestDist > 40) {
      setFocus(null);
      hideTip();
      race.cursor.classList.remove("is-on");
      return;
    }
    setFocus(best);
    race.cursor.setAttribute("x1", sc.x(k));
    race.cursor.setAttribute("x2", sc.x(k));
    race.cursor.classList.add("is-on");
    var team = model.teams.get(best);
    var s = model.series[best];
    var games = s.games[k] || [];
    showTip(
      [
        el(
          "div",
          { class: "fd-tip-head" },
          crest(team, 22),
          el("strong", { text: team.name }),
        ),
        el("div", {
          class: "fd-tip-meta",
          text:
            model.snapshots[k].label +
            " · " +
            s.pts[k] +
            " pts" +
            (s.pos[k] ? " · " + ordinal(s.pos[k]) : ""),
        }),
        games.map(function (m) {
          return matchLine(m, best);
        }),
        k > 0 && !games.length
          ? el("div", { class: "fd-tip-meta", text: "No game this matchweek" })
          : null,
      ],
      event.clientX,
      event.clientY,
    );
  }

  function inGroup(id) {
    if (state.raceGroup === "all") return true;
    var pos = state.model.series[id].pos[lastIndex()] || 0;
    var n = state.model.ids.length;
    return state.raceGroup === "top" ? pos <= 6 : pos > n - 6;
  }

  function applyRaceHighlight() {
    if (!race.svg) return;
    // Hover fades everything else; the selected team just stands out a little.
    race.svg.classList.toggle("has-focus", state.focus !== null);
    state.model.ids.forEach(function (id) {
      var on = id === state.focus;
      var dim = !inGroup(id);
      // Top six / Bottom six show just those six: a picked team outside them is muted
      // like the rest (hovering a line still brings it up).
      var picked = state.picked && id === state.team && !dim;
      [race.lines.get(id), race.ends.get(id)].forEach(function (node) {
        node.classList.toggle("is-focus", on);
        node.classList.toggle("is-selected", picked);
        node.classList.toggle("is-muted", dim && !on);
      });
    });
    [
      state.picked && inGroup(state.team) ? state.team : null,
      state.focus,
    ].forEach(function (id) {
      if (id === null || !race.lines.has(id)) return;
      race.lines.get(id).parentNode.appendChild(race.lines.get(id));
      race.ends.get(id).parentNode.appendChild(race.ends.get(id));
    });
  }

  function setFocus(id) {
    if (state.focus === id) return;
    state.focus = id;
    applyRaceHighlight();
    document.querySelectorAll("#fd-table tbody tr").forEach(function (tr) {
      tr.classList.toggle("is-focus", Number(tr.dataset.team) === id);
    });
  }

  // ---------------------------------------------------------------- player

  var scrub = document.getElementById("fd-scrub");
  var playBtn = document.getElementById("fd-play");
  var mwOut = document.getElementById("fd-mw");
  var anim = null;

  function setupPlayer() {
    var last = lastIndex();
    scrub.min = state.raceMode === "position" ? 1 : 0;
    scrub.max = last;
    scrub.value = state.k;
    scrub.disabled = last < 1;
    playBtn.disabled = last < 1;
    updateMw();
  }

  function updateMw() {
    var snap = state.model.snapshots[state.k];
    var compact = window.innerWidth < 640;
    mwOut.textContent =
      state.k === 0
        ? "Kick-off"
        : compact
          ? snap.short || snap.label
          : snap.label + (state.k === lastIndex() ? " · latest" : "");
    scrub.style.setProperty(
      "--fill",
      (scrub.max > scrub.min
        ? ((state.k - scrub.min) / (scrub.max - scrub.min)) * 100
        : 100) + "%",
    );
  }

  function goTo(k, animate) {
    var last = lastIndex();
    k = Math.max(Number(scrub.min), Math.min(k, last));
    if (k !== state.k) {
      state.k = k;
      scrub.value = k;
      updateMw();
      renderTable(true);
    }
    if (!animate || REDUCED_MOTION) {
      cancelAnimationFrame(anim);
      state.t = k;
      drawRace(k);
      return;
    }
    tweenTo(k, 380);
  }

  function tweenTo(target, duration) {
    cancelAnimationFrame(anim);
    var from = state.t;
    var started = performance.now();
    function frame(now) {
      var f = Math.min((now - started) / duration, 1);
      var eased = 1 - Math.pow(1 - f, 3);
      state.t = from + (target - from) * eased;
      drawRace(state.t);
      if (f < 1) anim = requestAnimationFrame(frame);
    }
    anim = requestAnimationFrame(frame);
  }

  function play() {
    var last = lastIndex();
    if (last < 1) return;
    if (state.k >= last) {
      state.k = Number(scrub.min);
      state.t = state.k;
      scrub.value = state.k;
      renderTable(false);
    }
    state.playing = true;
    root.classList.add("is-playing");
    playBtn.setAttribute("aria-label", "Pause");
    var lastTick = performance.now();
    cancelAnimationFrame(anim);
    function frame(now) {
      if (!state.playing) return;
      var dt = now - lastTick;
      lastTick = now;
      state.t = REDUCED_MOTION
        ? state.t + dt / MS_PER_ROUND
        : Math.min(state.t + dt / MS_PER_ROUND, last);
      var whole = Math.min(Math.floor(state.t), last);
      if (whole !== state.k) {
        state.k = whole;
        scrub.value = whole;
        updateMw();
        renderTable(true);
      }
      drawRace(REDUCED_MOTION ? whole : Math.min(state.t, last));
      if (state.t >= last) {
        state.t = last;
        pause();
        return;
      }
      anim = requestAnimationFrame(frame);
    }
    anim = requestAnimationFrame(frame);
  }

  function pause() {
    state.playing = false;
    root.classList.remove("is-playing");
    playBtn.setAttribute("aria-label", "Play the season");
    cancelAnimationFrame(anim);
  }

  playBtn.addEventListener("click", function () {
    if (state.playing) pause();
    else play();
  });
  scrub.addEventListener("input", function () {
    pause();
    goTo(Number(scrub.value), true);
  });

  // ---------------------------------------------------------------- table

  var rowNodes = new Map();

  function renderTable(animate) {
    var model = state.model;
    var tbody = document.querySelector("#fd-table tbody");
    var rows = standings(state.k, state.tableView);
    if (!rows) {
      // An earlier matchweek or another view, before the tables have landed: they draw it.
      model.tablesWanted = true;
      if (!model.tables && !model.tablesLoading) loadTables();
      return;
    }
    model.tablesWanted = false;
    var prevPos = new Map();
    if (state.k > 1 && state.tableView === "overall")
      model.ids.forEach(function (id) {
        prevPos.set(id, model.series[id].pos[state.k - 1]);
      });
    var showNext = state.k === lastIndex() && state.tableView === "overall";
    var nextGame = nextFixtures();
    var maxPts = Math.max.apply(
      null,
      rows
        .map(function (r) {
          return r.pts;
        })
        .concat([1]),
    );

    var before = new Map();
    if (animate && !REDUCED_MOTION) {
      rowNodes.forEach(function (tr, id) {
        before.set(id, tr.getBoundingClientRect().top);
      });
    }

    rows.forEach(function (r) {
      var team = model.teams.get(r.id);
      var tr = rowNodes.get(r.id);
      if (!tr) {
        tr = el("tr", { "data-team": r.id });
        tr.addEventListener("pointerenter", function () {
          setFocus(r.id);
        });
        tr.addEventListener("pointerleave", function () {
          setFocus(null);
        });
        rowNodes.set(r.id, tr);
      }
      var oldPts = tr.dataset.pts;
      clear(tr);
      var zone = state.tableView === "overall" ? zoneFor(r.pos) : null;
      tr.className = zone ? "fd-zone--" + zone.kind : "";
      if (state.picked && state.team === r.id) tr.classList.add("is-selected");
      var moved = prevPos.has(r.id) ? prevPos.get(r.id) - r.pos : 0;
      tr.appendChild(
        el(
          "td",
          { class: "fd-col-pos" },
          el("span", { class: "fd-pos", text: r.pos }),
          el("span", {
            class:
              "fd-move " +
              (moved > 0 ? "is-up" : moved < 0 ? "is-down" : "is-same"),
            title: moved
              ? (moved > 0 ? "Up " : "Down ") + Math.abs(moved)
              : "No change",
            text: moved > 0 ? "▲" : moved < 0 ? "▼" : "•",
          }),
        ),
      );
      tr.appendChild(
        el("th", { scope: "row", class: "fd-col-team" }, tableTeamButton(team)),
      );
      tr.appendChild(el("td", { class: "fd-col-played", text: r.p }));
      tr.appendChild(el("td", { class: "fd-col-wide", text: r.w }));
      tr.appendChild(el("td", { class: "fd-col-wide", text: r.d }));
      tr.appendChild(el("td", { class: "fd-col-wide", text: r.l }));
      tr.appendChild(el("td", { class: "fd-col-wide", text: r.gf }));
      tr.appendChild(el("td", { class: "fd-col-wide", text: r.ga }));
      tr.appendChild(
        el("td", {
          class: r.gd > 0 ? "fd-pos-gd" : r.gd < 0 ? "fd-neg-gd" : "",
          text: signed(r.gd),
        }),
      );
      var ptsCell = el(
        "td",
        { class: "fd-col-pts" },
        el("span", {
          class: "fd-pts-bar",
          style: { width: (r.pts / maxPts) * 100 + "%" },
          "aria-hidden": "true",
        }),
        el("strong", { text: r.pts }),
      );
      if (oldPts !== undefined && Number(oldPts) !== r.pts && animate)
        ptsCell.classList.add("is-bumped");
      tr.dataset.pts = r.pts;
      tr.appendChild(ptsCell);
      tr.appendChild(
        el("td", { class: "fd-col-form" }, formPills(r.form.slice(-5), r.id)),
      );
      var nextCell = el("td", { class: "fd-col-next" });
      var ng = showNext ? nextGame.get(r.id) : null;
      if (ng) {
        var opp = opponentOf(ng, r.id);
        nextCell.appendChild(
          el(
            "span",
            {
              class: "fd-next",
              title:
                (ng.home === r.id ? "vs " : "at ") +
                opp.name +
                (ng.when ? " · " + longDateFmt.format(ng.when) : ""),
            },
            crest(opp, 20),
            el("small", { text: ng.home === r.id ? "H" : "A" }),
          ),
        );
      }
      tr.appendChild(nextCell);
      tbody.appendChild(tr);
    });

    if (before.size) {
      rowNodes.forEach(function (tr, id) {
        var old = before.get(id);
        if (old === undefined) return;
        var delta = old - tr.getBoundingClientRect().top;
        if (Math.abs(delta) < 1) return;
        tr.animate(
          [
            { transform: "translateY(" + delta + "px)" },
            { transform: "translateY(0)" },
          ],
          { duration: 360, easing: "cubic-bezier(.2,.8,.2,1)" },
        );
      });
    }

    var sub = document.getElementById("fd-table-sub");
    var view = {
      overall: "",
      home: "Home games only",
      away: "Away games only",
      form: "Last six games",
      ht: "If every game had ended at half time",
    }[state.tableView];
    sub.textContent =
      (state.k === lastIndex()
        ? "As it stands"
        : "After " + model.snapshots[state.k].label.toLowerCase()) +
      (view ? " · " + view : "") +
      (state.k !== lastIndex()
        ? " · drag the slider above to travel in time"
        : "");
  }

  // Phones show the three-letter code; the full name stays for screen readers (season.css).
  function tableTeamButton(team) {
    var button = teamButton(team);
    button.lastChild.classList.add("fd-team-full");
    button.appendChild(
      el("span", {
        class: "fd-team-short",
        text: team.short,
        "aria-hidden": "true",
      }),
    );
    return button;
  }

  function formPills(entries, teamId) {
    return el(
      "span",
      { class: "fd-form" },
      entries.map(function (f, i) {
        var res = resultOf(f.match, teamId);
        var opp = opponentOf(f.match, teamId);
        return el("span", {
          class:
            "fd-pill fd-pill--" +
            f.r.toLowerCase() +
            (i === entries.length - 1 ? " is-latest" : ""),
          title:
            res.gf +
            "–" +
            res.ga +
            (res.home ? " vs " : " at ") +
            opp.name +
            " · " +
            dateFmt.format(f.match.when),
          text: f.r,
        });
      }),
    );
  }

  function nextFixtures() {
    var next = new Map();
    state.model.upcoming.forEach(function (m) {
      if (!next.has(m.home)) next.set(m.home, m);
      if (!next.has(m.away)) next.set(m.away, m);
    });
    return next;
  }

  function renderZones() {
    var list = clear(document.getElementById("fd-zones"));
    state.model.zones.forEach(function (z) {
      list.appendChild(
        el("li", { class: "fd-zone fd-zone-key--" + z.kind, text: z.label }),
      );
    });
  }

  // ---------------------------------------------------------------- team spotlight

  function renderTeamPicker() {
    var select = clear(document.getElementById("fd-team-select"));
    Array.from(state.model.teams.values())
      .sort(function (a, b) {
        return a.name.localeCompare(b.name);
      })
      .forEach(function (t) {
        select.appendChild(el("option", { value: t.id, text: t.name }));
      });
    if (state.team !== null) select.value = state.team;
  }

  function selectTeam(id, scroll) {
    if (!state.model.teams.has(id)) return;
    state.team = id;
    state.picked = true;
    state.h2hOpponent = null;
    document.getElementById("fd-team-select").value = id;
    var url = new URL(window.location.href);
    url.searchParams.set("team", id);
    history.replaceState(null, "", url);
    renderTeam();
    updateTeamTab();
    applyRaceHighlight();
    document.querySelectorAll("#fd-table tbody tr").forEach(function (tr) {
      tr.classList.toggle("is-selected", Number(tr.dataset.team) === id);
    });
    if (scroll) {
      // A team picked anywhere in the Overview opens it on the Team tab.
      var switching = currentView() !== "team";
      if (switching) setView("team", true);
      document.querySelector(".fd-tabs").scrollIntoView({
        behavior: REDUCED_MOTION || switching ? "auto" : "smooth",
        block: "start",
      });
    }
  }

  function updateTeamTab() {
    var team = state.model && state.model.teams.get(state.team);
    var show = team && (state.picked || state.teamSeen);
    document.getElementById("fd-tab-team-name").textContent = show
      ? team.name
      : "";
  }

  document
    .getElementById("fd-team-select")
    .addEventListener("change", function (event) {
      selectTeam(Number(event.target.value), false);
    });

  root.addEventListener("click", function (event) {
    var link = event.target.closest(".fd-team-link, [data-pick-team]");
    if (!link || !root.contains(link)) return;
    selectTeam(Number(link.dataset.team || link.dataset.pickTeam), true);
  });

  function difficulty(opponentId) {
    // 5 = hardest. Based on the opponent's current league position.
    var model = state.model;
    var pos =
      model.series[opponentId].pos[lastIndex()] ||
      Math.ceil(model.ids.length / 2);
    var n = model.ids.length || 20;
    return 5 - Math.min(4, Math.floor(((pos - 1) / n) * 5));
  }

  function renderTeam() {
    var body = clear(document.getElementById("fd-team-body"));
    var model = state.model;
    if (state.team === null || !model.teams.has(state.team)) {
      body.appendChild(
        el("p", { class: "fd-muted", text: "Pick a team to see its season." }),
      );
      return;
    }
    var id = state.team;
    var team = model.teams.get(id);
    var stats = teamSeason(id);
    var table = currentTable();
    var row = table.find(function (r) {
      return r.id === id;
    });
    var pace = Math.round(stats.ppg * model.gamesPerTeam);
    root.style.setProperty("--team-color", team.color);

    var hero = el(
      "div",
      { class: "fd-team-hero" },
      el("div", { class: "fd-team-crest" }, crest(team, 84)),
      el(
        "div",
        { class: "fd-team-id" },
        el("h3", { class: "fd-team-name", text: team.name }),
        el(
          "p",
          { class: "fd-team-line" },
          el("span", {
            class: "fd-team-pos",
            text: row.p ? ordinal(row.pos) : "—",
          }),
          el("span", {
            text:
              row.pts +
              " pts · " +
              row.w +
              "W " +
              row.d +
              "D " +
              row.l +
              "L · GD " +
              signed(row.gd),
          }),
        ),
        stats.streak
          ? el("span", {
              class: "fd-streak fd-streak--" + stats.streak.tone,
              text: stats.streak.text,
            })
          : null,
      ),
    );
    body.appendChild(hero);

    var tiles = el(
      "ul",
      { class: "fd-team-tiles" },
      statTile(
        "Points per game",
        fmt(stats.ppg),
        row.p ? "On pace for " + pace + " pts" : "",
      ),
      statTile(
        "Home",
        fmt(stats.homePpg),
        stats.homeGames + " games · ppg",
        splitBar(stats.homePpg),
      ),
      statTile(
        "Away",
        fmt(stats.awayPpg),
        stats.awayGames + " games · ppg",
        splitBar(stats.awayPpg),
      ),
      statTile(
        "Goals",
        row.gf + " : " + row.ga,
        row.p
          ? fmt(row.gf / row.p) +
              " scored, " +
              fmt(row.ga / row.p) +
              " conceded per game"
          : "",
      ),
      statTile(
        "Clean sheets",
        String(stats.cleanSheets),
        stats.failedToScore + " games without scoring",
      ),
    );
    body.appendChild(tiles);

    body.appendChild(
      el(
        "div",
        { class: "fd-team-insights" },
        el(
          "div",
          { class: "fd-team-insight" },
          el("h4", { class: "fd-subhead", text: "Projected finish" }),
          el("div", { id: "fd-team-proj" }),
        ),
        el(
          "div",
          { class: "fd-team-insight" },
          el("h4", { class: "fd-subhead", text: "Game state" }),
          halfTimePanel(id),
        ),
      ),
    );
    renderTeamProjection();

    var cols = el("div", { class: "fd-team-cols" });
    var left = el("div", { class: "fd-team-col fd-team-col--fill" });
    left.appendChild(
      el("h4", { class: "fd-subhead", text: "League position" }),
    );
    left.appendChild(positionSparkline(id));
    left.appendChild(el("h4", { class: "fd-subhead", text: "Last ten" }));
    left.appendChild(formTiles(stats.results.slice(-10), id));
    left.appendChild(el("h4", { class: "fd-subhead", text: "All results" }));
    left.appendChild(resultsList(stats.results.slice().reverse(), id));
    cols.appendChild(left);

    var right = el("div", { class: "fd-team-col" });
    right.appendChild(el("h4", { class: "fd-subhead", text: "Coming up" }));
    right.appendChild(fixtureList(stats.upcoming.slice(0, 6), id));
    right.appendChild(el("h4", { class: "fd-subhead", text: "Head to head" }));
    right.appendChild(h2hPanel(id, stats));
    cols.appendChild(right);
    body.appendChild(cols);

    body.appendChild(
      el(
        "div",
        { class: "fd-team-elo" },
        el("h4", {
          class: "fd-subhead",
          text: "Elo rating, every stored season",
        }),
        el("div", { id: "fd-team-elo" }),
      ),
    );
    renderTeamElo();
  }

  function statTile(label, value, note, extra) {
    return el(
      "li",
      { class: "fd-tile" },
      el("span", { class: "fd-tile-label", text: label }),
      el("span", { class: "fd-tile-value", text: value }),
      extra || null,
      note ? el("span", { class: "fd-tile-note", text: note }) : null,
    );
  }

  function splitBar(ppg) {
    return el(
      "span",
      { class: "fd-meter", "aria-hidden": "true" },
      el("span", { style: { width: Math.min(ppg / 3, 1) * 100 + "%" } }),
    );
  }

  function positionSparkline(id) {
    var model = state.model;
    var pos = model.series[id].pos.slice(1);
    var n = model.ids.length;
    var width = 560,
      height = 150,
      pad = { l: 26, r: 12, t: 10, b: 18 };
    var innerW = width - pad.l - pad.r,
      innerH = height - pad.t - pad.b;
    var maxK = Math.max(model.rounds, pos.length, 2);
    var x = function (k) {
      return pad.l + ((k - 1) / (maxK - 1)) * innerW;
    };
    var y = function (p) {
      return pad.t + ((p - 1) / Math.max(n - 1, 1)) * innerH;
    };
    var s = svg("svg", {
      class: "fd-spark",
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label": model.teams.get(id).name + " league position by matchweek",
    });
    var band = innerH / Math.max(n - 1, 1);
    model.zones.forEach(function (z) {
      if (z.from > n) return; // a zone past the bottom of a small table
      s.appendChild(
        svg("rect", {
          class: "fd-band fd-band--" + z.kind,
          x: pad.l,
          width: innerW,
          y: Math.max(y(z.from) - band / 2, pad.t),
          height:
            Math.min(y(z.to) + band / 2, pad.t + innerH) -
            Math.max(y(z.from) - band / 2, pad.t),
        }),
      );
    });
    [1, Math.ceil(n / 2), n].forEach(function (p) {
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: pad.l - 6,
          y: y(p) + 4,
          "text-anchor": "end",
          text: p,
        }),
      );
    });
    if (!pos.length) return s;
    var pts = pos.map(function (p, i) {
      return [x(i + 1), y(p)];
    });
    var area =
      pathFor(pts, true) +
      "L" +
      pts[pts.length - 1][0] +
      "," +
      (pad.t + innerH) +
      "L" +
      pts[0][0] +
      "," +
      (pad.t + innerH) +
      "Z";
    s.appendChild(svg("path", { class: "fd-spark-area", d: area }));
    s.appendChild(
      svg("path", { class: "fd-spark-line", d: pathFor(pts, true) }),
    );
    pts.forEach(function (p, i) {
      var dot = svg(
        "circle",
        {
          class: "fd-spark-dot",
          cx: p[0],
          cy: p[1],
          r: i === pts.length - 1 ? 4.5 : 2.5,
        },
        svg("title", {
          text: model.snapshots[i + 1].label + ": " + ordinal(pos[i]),
        }),
      );
      s.appendChild(dot);
    });
    var best = Math.min.apply(null, pos),
      worst = Math.max.apply(null, pos);
    s.appendChild(
      svg("text", {
        class: "fd-axis-label",
        x: width - pad.r,
        y: height - 2,
        "text-anchor": "end",
        text: "High " + ordinal(best) + " · Low " + ordinal(worst),
      }),
    );
    return s;
  }

  function formTiles(results, id) {
    if (!results.length)
      return el("p", { class: "fd-muted", text: "No games yet." });
    return el(
      "ol",
      { class: "fd-form-tiles" },
      results.map(function (r) {
        var opp = opponentOf(r.match, id);
        return el(
          "li",
          {
            class: "fd-form-tile fd-form-tile--" + r.r.toLowerCase(),
            title:
              (r.home ? "vs " : "at ") +
              opp.name +
              " · " +
              longDateFmt.format(r.match.when),
          },
          el("span", { class: "fd-form-letter", text: r.r }),
          crest(opp, 22),
          el("span", { class: "fd-form-score", text: r.gf + "–" + r.ga }),
          el("span", { class: "fd-form-ha", text: r.home ? "H" : "A" }),
        );
      }),
    );
  }

  function resultsList(results, id) {
    if (!results.length)
      return el("p", { class: "fd-muted", text: "No results yet." });
    return el(
      "ul",
      { class: "fd-list fd-list--scroll fd-list--fill" },
      results.map(function (r) {
        var opp = opponentOf(r.match, id);
        return el(
          "li",
          {
            class:
              "fd-list-row fd-list-row--h2h fd-list-row--" + r.r.toLowerCase(),
            "data-row-h2h": opp.id,
            title: "Head to head with " + opp.name,
          },
          el("span", {
            class: "fd-list-date",
            text: dateFmt.format(r.match.when),
          }),
          el("span", {
            class: "fd-pill fd-pill--" + r.r.toLowerCase(),
            text: r.r,
          }),
          el("span", { class: "fd-list-ha", text: r.home ? "H" : "A" }),
          el(
            "button",
            {
              type: "button",
              class: "fd-team-link fd-list-team",
              "data-team": opp.id,
              title: "View " + opp.name,
            },
            crest(opp, 20),
            el("span", { text: opp.name }),
          ),
          el("strong", { class: "fd-list-score", text: r.gf + "–" + r.ga }),
          h2hChip(opp),
        );
      }),
    );
  }

  function fixtureList(fixtures, id) {
    if (!fixtures.length)
      return el("p", {
        class: "fd-muted",
        text: "No fixtures left this season.",
      });
    return el(
      "ul",
      { class: "fd-list" },
      fixtures.map(function (m) {
        var opp = opponentOf(m, id);
        var diff = difficulty(opp.id);
        return el(
          "li",
          {
            class: "fd-list-row fd-list-row--h2h",
            "data-row-h2h": opp.id,
            title: "Head to head with " + opp.name,
          },
          el(
            "span",
            { class: "fd-list-date" },
            el("strong", { text: m.when ? relativeDays(m.when) : "TBC" }),
            m.when
              ? el("small", {
                  text:
                    longDateFmt.format(m.when) + " · " + timeFmt.format(m.when),
                })
              : null,
          ),
          el("span", { class: "fd-list-ha", text: m.home === id ? "H" : "A" }),
          el(
            "button",
            {
              type: "button",
              class: "fd-team-link fd-list-team",
              "data-team": opp.id,
              title: "View " + opp.name,
            },
            crest(opp, 20),
            el("span", { text: opp.name }),
          ),
          el("span", {
            class: "fd-fdr fd-fdr--" + diff,
            title: "Difficulty " + diff + " of 5 (opponent's league position)",
            text: diff,
          }),
          h2hChip(opp),
        );
      }),
    );
  }

  function h2hChip(opp) {
    return el("button", {
      type: "button",
      class: "fd-mini-btn",
      "data-h2h": opp.id,
      "aria-pressed": String(opp.id === state.h2hOpponent),
      "aria-label": "Head to head with " + opp.name,
      text: "H2H",
    });
  }

  // A row in the results or fixtures lists opens head to head with that
  // opponent; the team name inside it (a .fd-team-link) opens the spotlight
  // instead. The row is a mouse shortcut: its H2H chip is the keyboard route.
  root.addEventListener("click", function (event) {
    if (event.target.closest(".fd-team-link")) return;
    var btn = event.target.closest("[data-h2h], [data-row-h2h]");
    if (!btn || !root.contains(btn)) return;
    if (btn.matches("[data-row-h2h]") && hasSelection()) return;
    state.h2hOpponent = Number(btn.dataset.h2h || btn.dataset.rowH2h);
    var select = document.getElementById("fd-h2h-select");
    if (select) {
      select.value = state.h2hOpponent;
      loadH2h();
      select.closest(".fd-h2h").scrollIntoView({
        behavior: REDUCED_MOTION ? "auto" : "smooth",
        block: "nearest",
      });
    }
  });

  function h2hPanel(id, stats) {
    var model = state.model;
    if (state.h2hOpponent === null) {
      var next = stats.upcoming[0];
      state.h2hOpponent = next
        ? next.home === id
          ? next.away
          : next.home
        : model.ids.find(function (x) {
            return x !== id;
          });
    }
    var select = el("select", {
      id: "fd-h2h-select",
      "aria-label": "Opponent",
    });
    Array.from(model.teams.values())
      .filter(function (t) {
        return t.id !== id;
      })
      .sort(function (a, b) {
        return a.name.localeCompare(b.name);
      })
      .forEach(function (t) {
        select.appendChild(el("option", { value: t.id, text: t.name }));
      });
    select.value = state.h2hOpponent;
    select.addEventListener("change", function () {
      state.h2hOpponent = Number(select.value);
      loadH2h();
    });
    var wrap = el(
      "div",
      { class: "fd-h2h" },
      el(
        "label",
        { class: "fd-select fd-select--inline" },
        el("span", { text: "Against" }),
        select,
      ),
      el("div", {
        id: "fd-h2h-body",
        class: "fd-h2h-body",
        "aria-live": "polite",
      }),
    );
    setTimeout(loadH2h, 0);
    return wrap;
  }

  var h2hRequest = 0;

  function hasSelection() {
    var sel = window.getSelection && window.getSelection();
    return Boolean(sel && !sel.isCollapsed && sel.toString().trim());
  }

  function markH2hRows() {
    root.querySelectorAll("[data-row-h2h]").forEach(function (row) {
      var on = Number(row.dataset.rowH2h) === state.h2hOpponent;
      row.classList.toggle("is-h2h", on);
      var chip = row.querySelector("[data-h2h]");
      if (chip) chip.setAttribute("aria-pressed", String(on));
    });
  }

  function loadH2h() {
    var body = document.getElementById("fd-h2h-body");
    if (!body || state.team === null || state.h2hOpponent === null) return;
    markH2hRows();
    var a = state.team,
      b = state.h2hOpponent;
    var ticket = ++h2hRequest;
    body.classList.add("is-loading");
    var url =
      state.data.h2h_url +
      "?a=" +
      encodeURIComponent(a) +
      "&b=" +
      encodeURIComponent(b);
    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (r) {
        return r.ok ? r.json() : Promise.reject(r.status);
      })
      .then(function (data) {
        if (ticket !== h2hRequest) return;
        renderH2h(body, data);
      })
      .catch(function () {
        if (ticket !== h2hRequest) return;
        clear(body).appendChild(
          el("p", {
            class: "fd-muted",
            text: "Couldn't load the head-to-head just now.",
          }),
        );
      })
      .finally(function () {
        body.classList.remove("is-loading");
      });
  }

  function renderH2h(body, data) {
    clear(body);
    var model = state.model;
    var ta = model.teams.get(data.team_a),
      tb = model.teams.get(data.team_b);
    if (!data.played) {
      body.appendChild(
        el("p", {
          class: "fd-muted",
          text: "No meetings on record between these two yet.",
        }),
      );
      return;
    }
    var bar = el(
      "div",
      { class: "fd-h2h-bar", "aria-hidden": "true" },
      el("span", {
        class: "fd-h2h-a",
        style: { flexGrow: data.a_wins, background: ta.color },
      }),
      el("span", { class: "fd-h2h-d", style: { flexGrow: data.draws } }),
      el("span", {
        class: "fd-h2h-b",
        style: { flexGrow: data.b_wins, background: tb.color },
      }),
    );
    body.appendChild(
      el(
        "div",
        { class: "fd-h2h-summary" },
        el(
          "div",
          { class: "fd-h2h-side" },
          crest(ta, 36),
          el("strong", { text: data.a_wins }),
          el("small", { text: "wins" }),
        ),
        el(
          "div",
          { class: "fd-h2h-side" },
          el("strong", { text: data.draws }),
          el("small", { text: data.draws === 1 ? "draw" : "draws" }),
        ),
        el(
          "div",
          { class: "fd-h2h-side" },
          crest(tb, 36),
          el("strong", { text: data.b_wins }),
          el("small", { text: "wins" }),
        ),
      ),
    );
    body.appendChild(bar);
    body.appendChild(
      el("p", {
        class: "fd-h2h-note",
        text:
          data.played +
          (data.played === 1 ? " meeting" : " meetings") +
          " on record · goals " +
          data.a_goals +
          "–" +
          data.b_goals,
      }),
    );
    body.appendChild(
      el(
        "ul",
        { class: "fd-list" },
        data.meetings.slice(0, 8).map(function (m) {
          var tone = m.winner === "draw" ? "d" : m.winner === "a" ? "w" : "l";
          return el(
            "li",
            { class: "fd-list-row fd-list-row--" + tone },
            el("span", {
              class: "fd-list-date",
              text: m.date ? yearDateFmt.format(new Date(m.date)) : m.season,
            }),
            el(
              "span",
              { class: "fd-h2h-fixture" },
              el("span", { text: m.home }),
              el("strong", { class: "fd-list-score", text: m.hg + "–" + m.ag }),
              el("span", { text: m.away }),
            ),
          );
        }),
      ),
    );
  }

  // ---------------------------------------------------------------- scatter

  function renderScatter() {
    var model = state.model;
    var box = clear(document.getElementById("fd-scatter"));
    var rows = currentTable().filter(function (r) {
      return r.p > 0;
    });
    if (!rows.length) {
      box.appendChild(
        el("p", { class: "fd-muted", text: "Waiting for the first results." }),
      );
      return;
    }
    var width = 520,
      height = 400,
      pad = { l: 44, r: 18, t: 18, b: 40 };
    var innerW = width - pad.l - pad.r,
      innerH = height - pad.t - pad.b;
    var gfs = rows.map(function (r) {
      return r.gf / r.p;
    });
    var gas = rows.map(function (r) {
      return r.ga / r.p;
    });
    var xMax = Math.ceil(Math.max.apply(null, gfs) * 2 + 0.5) / 2;
    var yMax = Math.ceil(Math.max.apply(null, gas) * 2 + 0.5) / 2;
    var x = function (v) {
      return pad.l + (v / xMax) * innerW;
    };
    var y = function (v) {
      return pad.t + (v / yMax) * innerH;
    }; // low conceded at the top
    var avgGf =
      gfs.reduce(function (a, b) {
        return a + b;
      }, 0) / gfs.length;
    var avgGa =
      gas.reduce(function (a, b) {
        return a + b;
      }, 0) / gas.length;

    var s = svg("svg", {
      class: "fd-scatter-svg",
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label":
        "Goals scored per game against goals conceded per game for every team",
    });
    [
      [pad.l, pad.t, x(avgGf) - pad.l, y(avgGa) - pad.t, "Tight"],
      [
        x(avgGf),
        pad.t,
        pad.l + innerW - x(avgGf),
        y(avgGa) - pad.t,
        "Dominant",
      ],
      [
        pad.l,
        y(avgGa),
        x(avgGf) - pad.l,
        pad.t + innerH - y(avgGa),
        "Struggling",
      ],
      [
        x(avgGf),
        y(avgGa),
        pad.l + innerW - x(avgGf),
        pad.t + innerH - y(avgGa),
        "Entertainers",
      ],
    ].forEach(function (q, i) {
      s.appendChild(
        svg("rect", {
          class: "fd-quad fd-quad--" + i,
          x: q[0],
          y: q[1],
          width: Math.max(q[2], 0),
          height: Math.max(q[3], 0),
        }),
      );
      var tx = i % 2 ? q[0] + q[2] - 8 : q[0] + 8;
      var ty = i < 2 ? q[1] + 16 : q[1] + q[3] - 8;
      s.appendChild(
        svg("text", {
          class: "fd-quad-label",
          x: tx,
          y: ty,
          "text-anchor": i % 2 ? "end" : "start",
          text: q[4],
        }),
      );
    });
    s.appendChild(
      svg("line", {
        class: "fd-avg",
        x1: x(avgGf),
        x2: x(avgGf),
        y1: pad.t,
        y2: pad.t + innerH,
      }),
    );
    s.appendChild(
      svg("line", {
        class: "fd-avg",
        x1: pad.l,
        x2: pad.l + innerW,
        y1: y(avgGa),
        y2: y(avgGa),
      }),
    );
    for (var v = 0; v <= xMax; v += 0.5) {
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: x(v),
          y: height - 22,
          "text-anchor": "middle",
          text: v.toFixed(1),
        }),
      );
    }
    for (v = 0; v <= yMax; v += 0.5) {
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: pad.l - 8,
          y: y(v) + 4,
          "text-anchor": "end",
          text: v.toFixed(1),
        }),
      );
    }
    s.appendChild(
      svg("text", {
        class: "fd-axis-title",
        x: pad.l + innerW / 2,
        y: height - 4,
        "text-anchor": "middle",
        text: "Scored per game →",
      }),
    );
    s.appendChild(
      svg("text", {
        class: "fd-axis-title",
        x: 12,
        y: pad.t + innerH / 2,
        "text-anchor": "middle",
        transform: "rotate(-90 12 " + (pad.t + innerH / 2) + ")",
        text: "← Conceded per game",
      }),
    );

    rows.forEach(function (r) {
      var team = model.teams.get(r.id);
      var cx = x(r.gf / r.p),
        cy = y(r.ga / r.p);
      var g = svg("g", {
        class: "fd-dot",
        transform: "translate(" + cx + "," + cy + ")",
        tabindex: 0,
        "data-pick-team": r.id,
        role: "button",
        "aria-label":
          team.name +
          ": " +
          fmt(r.gf / r.p) +
          " scored, " +
          fmt(r.ga / r.p) +
          " conceded per game",
      });
      g.appendChild(svg("circle", { r: 13, fill: team.color }));
      if (team.crest)
        g.appendChild(
          svg("image", {
            href: team.crest,
            width: 18,
            height: 18,
            x: -9,
            y: -9,
          }),
        );
      g.addEventListener("pointerenter", function (event) {
        showTip(
          [
            el(
              "div",
              { class: "fd-tip-head" },
              crest(team, 22),
              el("strong", { text: team.name }),
            ),
            el("div", {
              class: "fd-tip-meta",
              text:
                ordinal(r.pos) +
                " · " +
                r.gf +
                " scored, " +
                r.ga +
                " conceded in " +
                r.p,
            }),
          ],
          event.clientX,
          event.clientY,
        );
      });
      g.addEventListener("pointerleave", hideTip);
      g.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectTeam(r.id, true);
        }
      });
      s.appendChild(g);
    });
    box.appendChild(s);
  }

  // ---------------------------------------------------------------- records

  /* Each record's label and how its value reads; a match record without a note. */
  var RECORDS = {
    biggest_win: ["Biggest win", null],
    goal_fest: [
      "Goal-fest",
      function (v) {
        return v + " goals";
      },
    ],
    longest_winning_run: [
      "Longest winning run",
      function (v) {
        return v + " wins";
      },
    ],
    longest_unbeaten_run: [
      "Longest unbeaten run",
      function (v) {
        return v + " games";
      },
    ],
    form_team: [
      "Form team",
      function (v) {
        return fmt(v) + " pts a game, last six";
      },
    ],
    most_goals: [
      "Most goals",
      function (v) {
        return v + " scored";
      },
    ],
    meanest_defence: [
      "Meanest defence",
      function (v) {
        return v + " conceded";
      },
    ],
    most_clean_sheets: [
      "Most clean sheets",
      function (v) {
        return v + " shut-outs";
      },
    ],
    fortress: [
      "Fortress",
      function (v) {
        return fmt(v) + " pts a game at home";
      },
    ],
    best_travellers: [
      "Best travellers",
      function (v) {
        return fmt(v) + " pts a game away";
      },
    ],
  };

  function renderRecords() {
    var model = state.model;
    var list = clear(document.getElementById("fd-records"));
    if (!model.played.length || !model.records.length) {
      list.appendChild(
        el("li", {
          class: "fd-muted",
          text: "Records appear once games are played.",
        }),
      );
      return;
    }
    model.records.forEach(function (row) {
      var spec = RECORDS[row[0]];
      if (!spec) return;
      var note = spec[1] ? spec[1](row[3]) : null;
      list.appendChild(
        row[1] !== null
          ? recordMatch(spec[0], model.matches[row[1]], note)
          : recordTeam(spec[0], row[2], note),
      );
    });
  }

  function recordTeam(label, id, value) {
    var team = state.model.teams.get(id);
    return el(
      "li",
      { class: "fd-record" },
      el("span", { class: "fd-record-label", text: label }),
      teamButton(team),
      el("span", { class: "fd-record-value", text: value }),
    );
  }

  function recordMatch(label, m, note) {
    var home = state.model.teams.get(m.home),
      away = state.model.teams.get(m.away);
    return el(
      "li",
      { class: "fd-record fd-record--match" },
      el("span", { class: "fd-record-label", text: label }),
      el(
        "span",
        { class: "fd-record-fixture" },
        teamButton(home, home.short),
        el("strong", { class: "fd-record-score", text: m.hg + "–" + m.ag }),
        teamButton(away, away.short),
      ),
      el("span", {
        class: "fd-record-value",
        text: (note ? note + " · " : "") + dateFmt.format(m.when),
      }),
    );
  }

  // ---------------------------------------------------------------- game state

  function pct(part, whole) {
    return whole ? Math.round((part / whole) * 100) + "%" : "–";
  }

  function renderGameState() {
    var box = clear(document.getElementById("fd-gamestate"));
    var model = state.model;
    var league = model.leagueGameState;
    if (!model.hasHt || !league) {
      box.appendChild(
        el("p", {
          class: "fd-muted",
          text: "No half-time scores stored for this season.",
        }),
      );
      return;
    }
    var decided = league.leaderWon + league.leaderDrew + league.leaderLost;
    var goals = league.firstHalfGoals + league.secondHalfGoals;
    var perTeam = model.ids.map(function (id) {
      return { id: id, gs: gameStateOf(id) };
    });
    var comebacks = perTeam.reduce(function (s, t) {
      return s + t.gs.behind.W;
    }, 0);
    box.appendChild(
      el(
        "ul",
        { class: "fd-gs-stats" },
        gsStat(
          pct(league.leaderWon, decided),
          "of half-time leaders won",
          league.leaderDrew + " drew, " + league.leaderLost + " lost",
        ),
        gsStat(
          String(comebacks),
          comebacks === 1 ? "comeback win" : "comeback wins",
          "from behind at the break",
        ),
        gsStat(
          pct(league.secondHalfGoals, goals),
          "of goals after the break",
          league.secondHalfGoals + " of " + goals,
        ),
      ),
    );
    box.appendChild(
      el(
        "div",
        { class: "fd-gs-lists" },
        gsList(
          "Points won from behind",
          perTeam,
          function (t) {
            return t.gs.pointsWonFromBehind;
          },
          function (t) {
            var b = t.gs.behind;
            return b.W + "W " + b.D + "D in " + b.n + " games behind";
          },
        ),
        gsList(
          "Points dropped from leads",
          perTeam,
          function (t) {
            return t.gs.pointsDroppedFromLead;
          },
          function (t) {
            var l = t.gs.lead;
            return l.D + "D " + l.L + "L in " + l.n + " games ahead";
          },
        ),
      ),
    );
  }

  function gsStat(value, label, note) {
    return el(
      "li",
      { class: "fd-gs-stat" },
      el("strong", { class: "fd-gs-value", text: value }),
      el("span", { class: "fd-gs-label", text: label }),
      el("span", { class: "fd-gs-note", text: note }),
    );
  }

  function gsList(title, perTeam, value, note) {
    var top = perTeam
      .filter(function (t) {
        return value(t) > 0;
      })
      .sort(function (a, b) {
        return value(b) - value(a);
      })
      .slice(0, 5);
    return el(
      "div",
      { class: "fd-gs-list" },
      el("h3", { class: "fd-subhead", text: title }),
      top.length
        ? el(
            "ol",
            { class: "fd-rank" },
            top.map(function (t) {
              return el(
                "li",
                { class: "fd-rank-row", title: note(t) },
                teamButton(state.model.teams.get(t.id)),
                el("strong", { class: "fd-rank-value", text: value(t) }),
              );
            }),
          )
        : el("p", { class: "fd-muted", text: "None yet." }),
    );
  }

  /* Team tab: W/D/L after leading, level and behind at half time, and goals by half. */
  function halfTimePanel(id) {
    if (!state.model.hasHt)
      return el("p", {
        class: "fd-muted",
        text: "No half-time scores stored for this season.",
      });
    var gs = gameStateOf(id);
    if (!gs.games) return el("p", { class: "fd-muted", text: "No games yet." });
    var rows = [
      ["lead", "Ahead at half time"],
      ["level", "Level at half time"],
      ["behind", "Behind at half time"],
    ].map(function (pair) {
      var rec = gs[pair[0]];
      return el(
        "li",
        { class: "fd-gs-row" },
        el("span", { class: "fd-gs-row-label", text: pair[1] }),
        wdlBar(rec),
        el("span", {
          class: "fd-gs-row-note",
          text: rec.n ? rec.W + "W " + rec.D + "D " + rec.L + "L" : "Never",
        }),
      );
    });
    var g = gs.goals;
    return el(
      "div",
      { class: "fd-gs-team" },
      el("ul", { class: "fd-gs-rows" }, rows),
      el(
        "p",
        { class: "fd-gs-halves" },
        el("span", {
          text: "Scored " + g.for1 + " before the break, " + g.for2 + " after",
        }),
        el("span", {
          text:
            "Conceded " +
            g.against1 +
            " before the break, " +
            g.against2 +
            " after",
        }),
      ),
    );
  }

  function wdlBar(rec) {
    var bar = el("span", {
      class: "fd-wdl",
      role: "img",
      "aria-label": rec.W + " won, " + rec.D + " drawn, " + rec.L + " lost",
    });
    ["W", "D", "L"].forEach(function (r) {
      if (rec[r])
        bar.appendChild(
          el("span", {
            class: "fd-wdl-" + r.toLowerCase(),
            style: { flexGrow: rec[r] },
          }),
        );
    });
    if (!rec.n) bar.classList.add("is-empty");
    return bar;
  }

  // ---------------------------------------------------------------- projection

  var Models = window.FootballModels;
  var SIM_RUNS = 5000;

  function scheduleProjection(eloReady) {
    var model = state.model;
    var sub = document.getElementById("fd-proj-sub");
    var box = clear(document.getElementById("fd-proj"));
    if (model.played.length < model.ids.length / 2) {
      sub.textContent = "";
      box.appendChild(
        el("p", {
          class: "fd-muted",
          text: "Projections start once the first matchweek is played.",
        }),
      );
      return;
    }
    sub.textContent = "Simulating the rest of the season…";
    // Once the Elo history is in (teams start from their pre-season rating), and after
    // first paint: the simulation takes a moment and nothing else waits on it.
    var forModel = model;
    Promise.resolve(eloReady)
      .catch(function () {
        return null;
      })
      .then(function (elo) {
        setTimeout(function () {
          if (state.model !== forModel) return;
          state.projection = computeProjection(forModel, preseasonElo(elo));
          renderProjection();
          renderTeamProjection();
        }, 30);
      });
  }

  /* Each team's Elo rating going into the shown season, or null without the history. */
  function preseasonElo(elo) {
    if (!elo || elo.league !== state.data.league.id) return null;
    var year = state.data.season.year;
    var out = {};
    state.model.ids.forEach(function (id) {
      var team = elo.data.teams[String(id)];
      var season = team && eloForSeason(team.series, year);
      if (season) out[id] = season.start;
    });
    return out;
  }

  function computeProjection(model, elo) {
    var fit = Models.fitStrengths(model.played, model.ids, elo);
    // xPts rates this season's performances alone, so it leaves the Elo prior out.
    var xpts = Models.expectedPoints(
      Models.fitStrengths(model.played, model.ids),
      model.played,
      model.ids,
    );
    var current = currentTable();
    var table = {};
    current.forEach(function (r) {
      table[r.id] = r;
    });
    var remaining = model.upcoming.concat(model.live);
    var sim = remaining.length
      ? Models.simulate(
          fit,
          table,
          remaining,
          model.ids,
          SIM_RUNS,
          (state.data.league.id || 1) * 10000 + (state.data.season.year || 0),
        )
      : null;
    return {
      fit: fit,
      xpts: xpts,
      table: table,
      sim: sim,
      remaining: remaining.length,
    };
  }

  /* Odds columns: the title, then each table zone. */
  function oddsColumns() {
    var cols = [{ label: "Title", from: 1, to: 1, kind: "title" }];
    state.model.zones.forEach(function (z) {
      if (z.from === 1 && z.to === 1) return;
      cols.push({ label: z.label, from: z.from, to: z.to, kind: z.kind });
    });
    return cols;
  }

  function zoneOdds(sim, col) {
    var p = 0;
    for (var pos = col.from; pos <= col.to; pos++)
      p += sim.posProb[pos - 1] || 0;
    return p;
  }

  function oddsText(p) {
    if (p <= 0) return "–";
    if (p < 0.005) return "<1%";
    if (p > 0.995) return ">99%";
    return Math.round(p * 100) + "%";
  }

  function renderProjection() {
    var proj = state.projection;
    var model = state.model;
    var box = clear(document.getElementById("fd-proj"));
    var sub = document.getElementById("fd-proj-sub");
    var ids = model.ids.slice();
    if (proj.sim) {
      sub.textContent =
        SIM_RUNS.toLocaleString() +
        " simulations of the " +
        proj.remaining +
        " games left, from a goals model of each team's attack and defence" +
        (proj.fit.eloPrior ? ", starting from pre-season Elo" : "") +
        ". Each run also varies team strength by how sure the model is of it. Bars show the middle 80% of final points.";
      ids.sort(function (a, b) {
        return (
          proj.sim[b].meanPts - proj.sim[a].meanPts ||
          proj.table[b].pts - proj.table[a].pts
        );
      });
    } else {
      sub.textContent =
        "Season complete. Expected points show what each team's goals for and against were worth, against the points it got.";
      ids.sort(function (a, b) {
        return proj.table[a].pos - proj.table[b].pos;
      });
    }
    var cols = proj.sim ? oddsColumns() : [];
    var axis = projectionAxis(proj, ids);
    var head = el(
      "tr",
      null,
      el(
        "th",
        { scope: "col", class: "fd-col-pos" },
        el("abbr", {
          title: proj.sim ? "Projected position" : "Final position",
          text: "#",
        }),
      ),
      el("th", { scope: "col", class: "fd-col-team", text: "Team" }),
      el(
        "th",
        { scope: "col" },
        el("abbr", { title: "Points now", text: "Pts" }),
      ),
      el(
        "th",
        { scope: "col" },
        el("abbr", {
          title:
            "Expected points from goals for and against, for the games played",
          text: "xPts",
        }),
      ),
      proj.sim
        ? [
            el("th", {
              scope: "col",
              class: "fd-proj-range-col",
              text: "Final points",
            }),
            cols.map(function (c) {
              return el("th", {
                scope: "col",
                class: "fd-proj-odds-col",
                text: c.label,
              });
            }),
          ]
        : null,
    );
    var body = el("tbody");
    ids.forEach(function (id, i) {
      var team = model.teams.get(id);
      var row = proj.table[id];
      var diff = row.pts - proj.xpts[id];
      var tr = el(
        "tr",
        { "data-team": id },
        el(
          "td",
          { class: "fd-col-pos" },
          el("span", { class: "fd-pos", text: i + 1 }),
        ),
        el("td", { class: "fd-col-team" }, tableTeamButton(team)),
        el("td", { class: "fd-num", text: row.pts }),
        el(
          "td",
          { class: "fd-num fd-proj-xpts" },
          el("span", { text: fmt(proj.xpts[id], 1) }),
          el("span", {
            class:
              "fd-proj-diff" +
              (diff >= 1.5 ? " is-over" : diff <= -1.5 ? " is-under" : ""),
            title:
              diff >= 0
                ? fmt(diff, 1) + " points more than the goals suggest"
                : fmt(-diff, 1) + " points fewer than the goals suggest",
            text: (diff >= 0 ? "+" : "−") + fmt(Math.abs(diff), 1),
          }),
        ),
      );
      if (proj.sim) {
        var s = proj.sim[id];
        tr.appendChild(
          el("td", { class: "fd-proj-range-col" }, rangeBar(s, row.pts, axis)),
        );
        cols.forEach(function (c) {
          var p = zoneOdds(s, c);
          var bad = c.kind === "rel" || c.kind === "playoff";
          var cell = el("td", {
            class:
              "fd-proj-odds" +
              (bad ? " is-bad" : "") +
              (p <= 0 ? " is-zero" : ""),
            text: oddsText(p),
          });
          cell.style.setProperty("--p", Math.min(p, 1).toFixed(3));
          tr.appendChild(cell);
        });
      }
      body.appendChild(tr);
    });
    box.appendChild(
      el(
        "div",
        { class: "fd-table-wrap" },
        el(
          "table",
          { class: "fd-table fd-proj-table" },
          el("thead", null, head),
          body,
        ),
      ),
    );
    if (proj.sim)
      box.appendChild(
        el("p", {
          class: "fd-proj-note",
          text: "A model, not a crystal ball: it knows only this season's goals, nothing about injuries, transfers or form swings.",
        }),
      );
  }

  function projectionAxis(proj, ids) {
    var lo = Infinity,
      hi = -Infinity;
    ids.forEach(function (id) {
      if (proj.sim) {
        lo = Math.min(lo, proj.sim[id].lowPts);
        hi = Math.max(hi, proj.sim[id].highPts);
      }
      lo = Math.min(lo, proj.table[id].pts);
      hi = Math.max(hi, proj.table[id].pts);
    });
    return { lo: Math.max(0, lo - 2), hi: hi + 2 };
  }

  function rangeBar(s, now, axis) {
    var span = Math.max(axis.hi - axis.lo, 1);
    var at = function (v) {
      return ((v - axis.lo) / span) * 100 + "%";
    };
    var mean = Math.round(s.meanPts);
    return el(
      "div",
      {
        class: "fd-range",
        title:
          "Now " +
          now +
          " · projected " +
          mean +
          " (" +
          s.lowPts +
          "–" +
          s.highPts +
          " in 8 of 10 runs)",
      },
      el("span", { class: "fd-range-now", style: { left: at(now) } }),
      el("span", {
        class: "fd-range-band",
        style: {
          left: at(s.lowPts),
          width: ((s.highPts - s.lowPts) / span) * 100 + "%",
        },
      }),
      el("span", { class: "fd-range-mean", style: { left: at(s.meanPts) } }),
      el("span", { class: "fd-range-label", text: mean }),
    );
  }

  /* Team tab: projected points and the chance of each final position. */
  function renderTeamProjection() {
    var box = document.getElementById("fd-team-proj");
    if (!box) return;
    clear(box);
    var proj = state.projection;
    var id = state.team;
    if (!proj) {
      box.appendChild(
        el("p", {
          class: "fd-muted",
          text:
            state.model.played.length < state.model.ids.length / 2
              ? "Projections start once the first matchweek is played."
              : "Simulating…",
        }),
      );
      return;
    }
    var row = proj.table[id];
    var diff = row.pts - proj.xpts[id];
    var lines = [];
    if (proj.sim) {
      var s = proj.sim[id];
      var likely = s.posProb.indexOf(Math.max.apply(null, s.posProb)) + 1;
      lines.push(
        el(
          "p",
          { class: "fd-proj-team-line" },
          el("strong", { text: Math.round(s.meanPts) + " pts" }),
          el("span", {
            text:
              " projected (" +
              s.lowPts +
              "–" +
              s.highPts +
              "). Most likely " +
              ordinal(likely) +
              ", " +
              oddsText(s.posProb[likely - 1]) +
              ".",
          }),
        ),
      );
    }
    lines.push(
      el("p", {
        class: "fd-proj-team-line fd-muted",
        text:
          "Expected points so far " +
          fmt(proj.xpts[id], 1) +
          " against " +
          row.pts +
          " actual (" +
          (diff >= 0 ? "+" : "−") +
          fmt(Math.abs(diff), 1) +
          ").",
      }),
    );
    box.appendChild(el("div", null, lines));
    if (proj.sim) box.appendChild(positionOdds(proj.sim[id].posProb));
  }

  function positionOdds(posProb) {
    var n = posProb.length;
    var width = 560,
      height = 120,
      pad = { l: 4, r: 4, t: 14, b: 18 };
    var innerW = width - pad.l - pad.r,
      innerH = height - pad.t - pad.b;
    var slot = innerW / n,
      barW = Math.max(slot - 3, 2);
    var top = Math.max.apply(null, posProb.concat([0.01]));
    var s = svg("svg", {
      class: "fd-odds-chart",
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label": "Chance of each final position",
    });
    state.model.zones.forEach(function (z) {
      if (z.from > n) return;
      s.appendChild(
        svg("rect", {
          class: "fd-band fd-band--" + z.kind,
          x: pad.l + (z.from - 1) * slot,
          width: (Math.min(z.to, n) - z.from + 1) * slot,
          y: pad.t,
          height: innerH,
        }),
      );
    });
    posProb.forEach(function (p, i) {
      var h = (p / top) * innerH;
      var x = pad.l + i * slot + (slot - barW) / 2;
      if (p > 0)
        s.appendChild(
          svg(
            "rect",
            {
              class: "fd-odds-bar",
              x: x,
              width: barW,
              y: pad.t + innerH - Math.max(h, 1.5),
              height: Math.max(h, 1.5),
              rx: Math.min(4, barW / 2),
            },
            svg("title", { text: ordinal(i + 1) + ": " + oddsText(p) }),
          ),
        );
      if (p >= top * 0.25 && p >= 0.05)
        s.appendChild(
          svg("text", {
            class: "fd-axis-label",
            x: x + barW / 2,
            y: pad.t + innerH - h - 3,
            "text-anchor": "middle",
            text: Math.round(p * 100) + "%",
          }),
        );
      if (i === 0 || i === n - 1 || (i + 1) % 5 === 0)
        s.appendChild(
          svg("text", {
            class: "fd-axis-label",
            x: x + barW / 2,
            y: height - 4,
            "text-anchor": "middle",
            text: ordinal(i + 1),
          }),
        );
    });
    return s;
  }

  // ---------------------------------------------------------------- Elo

  /* Fetch (or reuse) the league's Elo history. Resolves to it, or null if unavailable. */
  function loadElo() {
    var league = state.data.league.id;
    if (state.elo && state.elo.league === league) {
      renderElo();
      renderTeamElo();
      return Promise.resolve(state.elo);
    }
    state.elo = null;
    renderElo();
    if (!state.data.elo_url || !league) return Promise.resolve(null);
    return fetch(state.data.elo_url + "?league=" + encodeURIComponent(league), {
      headers: { Accept: "application/json" },
    })
      .then(function (r) {
        return r.ok ? r.json() : Promise.reject(r.status);
      })
      .then(function (data) {
        if (state.data.league.id !== league) return null;
        state.elo = { league: league, data: data };
        renderElo();
        renderTeamElo();
        return state.elo;
      })
      .catch(function () {
        var list = clear(document.getElementById("fd-elo"));
        list.appendChild(
          el("li", {
            class: "fd-muted",
            text: "Couldn't load the ratings just now.",
          }),
        );
        return null;
      });
  }

  var EPOCH_DAY = 86400000;

  /* A team's rating at the end of the shown season, and at its start. */
  function eloForSeason(series, year) {
    var start = null,
      end = null;
    for (var i = 0; i < series.length; i++) {
      if (series[i][1] !== year) continue;
      if (start === null) start = series[i][2];
      end = series[i][2];
    }
    return start === null ? null : { start: start, end: end };
  }

  function renderElo() {
    var list = clear(document.getElementById("fd-elo"));
    var sub = document.getElementById("fd-elo-sub");
    sub.textContent =
      "Team strength from every stored result in this league. 1500 is average.";
    if (!state.elo) {
      list.appendChild(
        el("li", { class: "fd-muted", text: "Loading ratings…" }),
      );
      return;
    }
    var data = state.elo.data;
    var year = state.data.season.year;
    var rows = [];
    state.model.ids.forEach(function (id) {
      var t = data.teams[String(id)];
      var r = t && eloForSeason(t.series, year);
      if (r) rows.push({ id: id, end: r.end, change: r.end - r.start });
    });
    if (!rows.length) {
      list.appendChild(
        el("li", {
          class: "fd-muted",
          text: "No ratings for this season yet.",
        }),
      );
      return;
    }
    sub.textContent =
      "Team strength from every result in this league since " +
      data.seasons[0].label +
      ", weighted by margin and opponent. 1500 is average; change is over this season.";
    rows.sort(function (a, b) {
      return b.end - a.end;
    });
    var hi = rows[0].end,
      lo = rows[rows.length - 1].end;
    rows.forEach(function (r, i) {
      list.appendChild(
        el(
          "li",
          { class: "fd-elo-row" },
          el("span", { class: "fd-elo-rank", text: i + 1 }),
          teamButton(state.model.teams.get(r.id)),
          el(
            "span",
            { class: "fd-meter fd-elo-meter", "aria-hidden": "true" },
            el("span", {
              style: {
                width:
                  (hi > lo ? 15 + ((r.end - lo) / (hi - lo)) * 85 : 100) + "%",
              },
            }),
          ),
          el("strong", { class: "fd-elo-value", text: Math.round(r.end) }),
          el("span", {
            class:
              "fd-elo-change" +
              (r.change >= 1 ? " is-up" : r.change <= -1 ? " is-down" : ""),
            text: (r.change >= 0 ? "+" : "−") + Math.abs(Math.round(r.change)),
          }),
        ),
      );
    });
  }

  /* Team tab: the team's rating across every stored season of this league. */
  function renderTeamElo() {
    var box = document.getElementById("fd-team-elo");
    if (!box) return;
    clear(box);
    if (!state.elo) {
      box.appendChild(el("p", { class: "fd-muted", text: "Loading ratings…" }));
      return;
    }
    var data = state.elo.data;
    var t = data.teams[String(state.team)];
    if (!t || !t.series.length) {
      box.appendChild(
        el("p", {
          class: "fd-muted",
          text: "No rating history for this team.",
        }),
      );
      return;
    }
    box.appendChild(eloChart(data, t));
  }

  function eloChart(data, t) {
    var series = t.series;
    var seasons = data.seasons;
    var width = 900,
      height = 220,
      pad = { l: 40, r: 14, t: 12, b: 24 };
    var innerW = width - pad.l - pad.r,
      innerH = height - pad.t - pad.b;
    var d0 = seasons[0].start,
      d1 = seasons[seasons.length - 1].end;
    var lo = 1500,
      hi = 1500;
    series.forEach(function (p) {
      lo = Math.min(lo, p[2]);
      hi = Math.max(hi, p[2]);
    });
    lo = Math.floor((lo - 20) / 50) * 50;
    hi = Math.ceil((hi + 20) / 50) * 50;
    var x = function (day) {
      return pad.l + ((day - d0) / Math.max(d1 - d0, 1)) * innerW;
    };
    var y = function (r) {
      return pad.t + (1 - (r - lo) / (hi - lo)) * innerH;
    };
    var s = svg("svg", {
      class: "fd-elo-chart",
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label": t.name + " Elo rating by date",
    });
    var shown = state.data.season.year;
    seasons.forEach(function (season, i) {
      if (season.year === shown)
        s.appendChild(
          svg("rect", {
            class: "fd-elo-current",
            x: x(season.start),
            y: pad.t,
            width: Math.max(x(season.end) - x(season.start), 2),
            height: innerH,
          }),
        );
      if (i > 0)
        s.appendChild(
          svg("line", {
            class: "fd-elo-divider",
            x1: x(season.start),
            x2: x(season.start),
            y1: pad.t,
            y2: pad.t + innerH,
          }),
        );
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: (x(season.start) + x(season.end)) / 2,
          y: height - 6,
          "text-anchor": "middle",
          text: season.label,
        }),
      );
    });
    for (var g = lo; g <= hi; g += hi - lo > 300 ? 100 : 50) {
      s.appendChild(
        svg("line", {
          class: g === 1500 ? "fd-elo-avg" : "fd-elo-gridline",
          x1: pad.l,
          x2: width - pad.r,
          y1: y(g),
          y2: y(g),
        }),
      );
      s.appendChild(
        svg("text", {
          class: "fd-axis-label",
          x: pad.l - 6,
          y: y(g) + 4,
          "text-anchor": "end",
          text: g,
        }),
      );
    }
    // One path per unbroken run of seasons: a team out of the league leaves a gap.
    var runs = [],
      current = [];
    series.forEach(function (p, i) {
      var prev = series[i - 1];
      if (prev && p[1] - prev[1] > 1) {
        runs.push(current);
        current = [];
      }
      current.push([x(p[0]), y(p[2])]);
    });
    runs.push(current);
    runs.forEach(function (pts) {
      if (pts.length > 1)
        s.appendChild(
          svg("path", { class: "fd-elo-line", d: pathFor(pts, false) }),
        );
    });
    var peak = series.reduce(function (a, b) {
      return b[2] > a[2] ? b : a;
    });
    var last = series[series.length - 1];
    [peak, last].forEach(function (p, i) {
      s.appendChild(
        svg("circle", {
          class: "fd-elo-dot",
          cx: x(p[0]),
          cy: y(p[2]),
          r: i ? 4.5 : 3.5,
        }),
      );
    });
    s.appendChild(
      svg("text", {
        class: "fd-axis-label fd-elo-peak",
        x: Math.min(Math.max(x(peak[0]), pad.l + 40), width - pad.r - 40),
        y: Math.max(y(peak[2]) - 8, pad.t + 8),
        "text-anchor": "middle",
        text: "Peak " + Math.round(peak[2]),
      }),
    );
    // Hover: the nearest rating to the pointer, by date.
    var guide = svg("line", {
      class: "fd-elo-guide",
      y1: pad.t,
      y2: pad.t + innerH,
      visibility: "hidden",
    });
    var marker = svg("circle", {
      class: "fd-elo-dot",
      r: 4,
      visibility: "hidden",
    });
    s.appendChild(guide);
    s.appendChild(marker);
    var hit = svg("rect", {
      x: pad.l,
      y: pad.t,
      width: innerW,
      height: innerH,
      fill: "transparent",
    });
    hit.addEventListener("pointermove", function (event) {
      var box = s.getBoundingClientRect();
      var px = ((event.clientX - box.left) / box.width) * width;
      var best = series[0];
      series.forEach(function (p) {
        if (Math.abs(x(p[0]) - px) < Math.abs(x(best[0]) - px)) best = p;
      });
      guide.setAttribute("x1", x(best[0]));
      guide.setAttribute("x2", x(best[0]));
      guide.setAttribute("visibility", "visible");
      marker.setAttribute("cx", x(best[0]));
      marker.setAttribute("cy", y(best[2]));
      marker.setAttribute("visibility", "visible");
      showTip(
        el(
          "div",
          null,
          el("strong", { text: Math.round(best[2]) }),
          el("span", {
            text: " · " + yearDateFmt.format(new Date(best[0] * EPOCH_DAY)),
          }),
        ),
        event.clientX,
        event.clientY,
      );
    });
    hit.addEventListener("pointerleave", function () {
      guide.setAttribute("visibility", "hidden");
      marker.setAttribute("visibility", "hidden");
      hideTip();
    });
    s.appendChild(hit);
    return s;
  }

  // ---------------------------------------------------------------- results grid

  function renderGrid() {
    var model = state.model;
    var grid = clear(document.getElementById("fd-grid"));
    var order = currentTable().map(function (r) {
      return r.id;
    });
    var lookup = new Map();
    model.matches.forEach(function (m) {
      lookup.set(m.home + ":" + m.away, m);
    });

    var head = el(
      "tr",
      null,
      el(
        "th",
        { class: "fd-grid-corner", scope: "col" },
        el("span", { class: "visually-hidden", text: "Home team" }),
      ),
    );
    order.forEach(function (id, col) {
      var t = model.teams.get(id);
      head.appendChild(
        el(
          "th",
          { scope: "col", "data-col": col, title: t.name },
          crest(t, 20),
          el("span", { class: "fd-grid-code", text: t.short }),
        ),
      );
    });
    grid.appendChild(el("thead", null, head));

    var tbody = el("tbody");
    order.forEach(function (homeId) {
      var ht = model.teams.get(homeId);
      var tr = el(
        "tr",
        null,
        el(
          "th",
          { scope: "row" },
          el(
            "button",
            {
              type: "button",
              class: "fd-team-link",
              "data-team": homeId,
              title: ht.name,
            },
            crest(ht, 20),
            el("span", { text: ht.short }),
          ),
        ),
      );
      order.forEach(function (awayId, col) {
        if (homeId === awayId) {
          tr.appendChild(
            el("td", {
              class: "fd-grid-self",
              "data-col": col,
              "aria-hidden": "true",
            }),
          );
          return;
        }
        var m = lookup.get(homeId + ":" + awayId);
        var at = model.teams.get(awayId);
        if (!m) {
          tr.appendChild(el("td", { "data-col": col }));
        } else if (m.state === "played" || m.state === "live") {
          var tone = m.hg > m.ag ? "w" : m.hg === m.ag ? "d" : "l";
          tr.appendChild(
            el("td", {
              class:
                "fd-grid-res fd-grid-res--" +
                tone +
                (m.state === "live" ? " is-live" : ""),
              "data-col": col,
              title:
                ht.name +
                " " +
                m.hg +
                "–" +
                m.ag +
                " " +
                at.name +
                (m.when ? " · " + dateFmt.format(m.when) : ""),
              text: m.hg + "–" + m.ag,
            }),
          );
        } else {
          tr.appendChild(
            el("td", {
              class: "fd-grid-todo",
              "data-col": col,
              title:
                ht.name +
                " v " +
                at.name +
                (m.when ? " · " + longDateFmt.format(m.when) : ""),
              text: m.when ? dateFmt.format(m.when) : "TBC",
            }),
          );
        }
      });
      tbody.appendChild(tr);
    });
    grid.appendChild(tbody);
  }

  var gridEl = document.getElementById("fd-grid");
  gridEl.addEventListener("pointerover", function (event) {
    var cell = event.target.closest("td, th");
    gridEl.querySelectorAll(".is-cross").forEach(function (c) {
      c.classList.remove("is-cross");
    });
    if (!cell || cell.dataset.col === undefined) return;
    var col = cell.dataset.col;
    gridEl.querySelectorAll('[data-col="' + col + '"]').forEach(function (c) {
      c.classList.add("is-cross");
    });
    cell.parentNode.querySelectorAll("td, th").forEach(function (c) {
      c.classList.add("is-cross");
    });
  });
  gridEl.addEventListener("pointerleave", function () {
    gridEl.querySelectorAll(".is-cross").forEach(function (c) {
      c.classList.remove("is-cross");
    });
  });

  // ---------------------------------------------------------------- controls

  document.querySelectorAll("[data-race-mode]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.raceMode = btn.dataset.raceMode;
      pressed("[data-race-mode]", btn);
      document.getElementById("fd-race-title").nextElementSibling.textContent =
        state.raceMode === "position"
          ? "League position after every matchweek, with the table zones behind. Hover a line for the result behind each step."
          : "Every team's points, matchweek by matchweek. Hover a line for the result behind each step.";
      if (state.raceMode === "position" && state.k < 1) {
        state.k = Math.min(1, lastIndex());
        state.t = state.k;
      }
      setupPlayer();
      buildRace();
    });
  });

  document.querySelectorAll("[data-race-group]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.raceGroup = btn.dataset.raceGroup;
      pressed("[data-race-group]", btn);
      applyRaceHighlight();
    });
  });

  document.querySelectorAll("[data-table-view]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.tableView = btn.dataset.tableView;
      pressed("[data-table-view]", btn);
      renderTable(true);
    });
  });

  function pressed(selector, active) {
    document.querySelectorAll(selector).forEach(function (b) {
      b.setAttribute("aria-pressed", String(b === active));
    });
  }

  var picker = document.getElementById("fd-picker");

  // Season labels follow the league's calendar: "2025/26" (August–May) or "2025" (calendar year).
  function relabelSeasons() {
    var league = document.getElementById("fd-league");
    var chosen = league.options[league.selectedIndex];
    var calendar = chosen ? chosen.dataset.calendar : "split";
    document
      .querySelectorAll("#fd-season option[data-split]")
      .forEach(function (option) {
        option.textContent =
          calendar === "calendar"
            ? option.dataset.calendar
            : option.dataset.split;
      });
  }

  picker.addEventListener("change", function (event) {
    if (event.target && event.target.id === "fd-league") relabelSeasons();
    var params = new URLSearchParams(new FormData(picker));
    loadSeason(params);
  });

  function loadSeason(params) {
    pause();
    root.classList.add("is-loading");
    fetch(root.dataset.seasonUrl + "?" + params.toString(), {
      headers: { Accept: "application/json" },
    })
      .then(function (r) {
        return r.ok ? r.json() : Promise.reject(r.status);
      })
      .then(function (data) {
        var url = new URL(window.location.href);
        params.forEach(function (value, key) {
          url.searchParams.set(key, value);
        });
        if (
          state.team !== null &&
          !data.teams.some(function (t) {
            return t.id === state.team;
          })
        )
          url.searchParams.delete("team");
        history.replaceState(null, "", url);
        init(data);
      })
      .catch(function () {
        if (window.Feedback)
          window.Feedback.toast("Couldn't load that season.", {
            variant: "warning",
          });
      })
      .finally(function () {
        root.classList.remove("is-loading");
      });
  }

  document.addEventListener("football:refresh", function () {
    loadSeason(new URLSearchParams(new FormData(picker)));
  });

  var resizeTimer;
  var lastWidth = 0;
  function rebuildRaceIfResized() {
    var w = document.getElementById("fd-race-chart").clientWidth;
    // Zero while the Overview tab is hidden: wait until it is shown.
    if (state.model && w > 0 && Math.abs(w - lastWidth) > 4) {
      lastWidth = w;
      buildRace();
    }
  }

  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(rebuildRaceIfResized, 150);
  });

  // ---------------------------------------------------------------- tabs
  // Overview (league-wide charts) and Team (one team's spotlight). The view is kept
  // in the URL (?view=team) so it survives reloads, links and the Back button.

  var tabs = Array.from(root.querySelectorAll(".fd-tab"));

  function currentView() {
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
      updateTeamTab();
    }
  }

  function setView(view, push) {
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
    if (state.model && team && team !== state.team) selectTeam(team, false);
  });

  // ---------------------------------------------------------------- init

  function init(data) {
    state.data = data;
    var hasData = data.matches && data.matches.length > 0;
    document.getElementById("fd-empty").hidden = hasData;
    document.getElementById("fd-body").hidden = !hasData;
    document.getElementById("fd-league-name").textContent =
      data.league.name || "Football";
    document.getElementById("fd-season-label").textContent =
      data.season.label || "";
    if (!hasData) return;

    state.model = buildModel(data);
    state.projection = null;
    var htButton = document.querySelector('[data-table-view="ht"]');
    htButton.hidden = !state.model.hasHt;
    if (!state.model.hasHt && state.tableView === "ht") {
      state.tableView = "overall";
      pressed(
        "[data-table-view]",
        document.querySelector('[data-table-view="overall"]'),
      );
    }
    rowNodes = new Map();
    clear(document.querySelector("#fd-table tbody"));
    state.k = lastIndex();
    state.t = state.k;
    var wanted = Number(
      root.dataset.team ||
        new URL(window.location.href).searchParams.get("team"),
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

    renderKpis();
    setupPlayer();
    buildRace();
    lastWidth = document.getElementById("fd-race-chart").clientWidth;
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

  var initial = document.getElementById("fd-season-data");
  init(
    initial
      ? JSON.parse(initial.textContent)
      : { matches: [], teams: [], league: {}, season: {} },
  );
})();
