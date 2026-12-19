/*
 * Football maths for the data page, kept apart from the drawing in season.js: half-time
 * game state, a goals model of each team's attack and defence, expected points, and a
 * Monte Carlo projection of the rest of the season.
 *
 * Pure functions over plain match objects ({home, away, hg, ag, hth, hta}), exposed as
 * window.FootballModels (or module.exports under Node, for checking by hand).
 */
(function (global) {
  "use strict";

  // ---------------------------------------------------------------- game state

  /* "lead", "level" or "behind" at half time, from teamId's side; null without a score. */
  function halfTimeState(match, teamId) {
    if (match.hth === null || match.hth === undefined) return null;
    if (match.hta === null || match.hta === undefined) return null;
    var mine = match.home === teamId ? match.hth : match.hta;
    var theirs = match.home === teamId ? match.hta : match.hth;
    return mine > theirs ? "lead" : mine < theirs ? "behind" : "level";
  }

  function fullTimeResult(match, teamId) {
    var mine = match.home === teamId ? match.hg : match.ag;
    var theirs = match.home === teamId ? match.ag : match.hg;
    return mine > theirs ? "W" : mine < theirs ? "L" : "D";
  }

  var POINTS = { W: 3, D: 1, L: 0 };

  /*
   * One team's half-time record: W/D/L after leading, level and behind at the break,
   * points won from losing positions, points dropped from winning ones, and goals by half.
   */
  function teamGameState(matches, teamId) {
    var out = {
      games: 0,
      lead: { W: 0, D: 0, L: 0, n: 0 },
      level: { W: 0, D: 0, L: 0, n: 0 },
      behind: { W: 0, D: 0, L: 0, n: 0 },
      pointsWonFromBehind: 0,
      pointsDroppedFromLead: 0,
      goals: { for1: 0, for2: 0, against1: 0, against2: 0 },
    };
    matches.forEach(function (m) {
      if (m.home !== teamId && m.away !== teamId) return;
      var ht = halfTimeState(m, teamId);
      if (!ht) return;
      var r = fullTimeResult(m, teamId);
      out.games++;
      out[ht][r]++;
      out[ht].n++;
      if (ht === "behind") out.pointsWonFromBehind += POINTS[r];
      if (ht === "lead") out.pointsDroppedFromLead += 3 - POINTS[r];
      var home = m.home === teamId;
      var f1 = home ? m.hth : m.hta,
        a1 = home ? m.hta : m.hth;
      var f = home ? m.hg : m.ag,
        a = home ? m.ag : m.hg;
      out.goals.for1 += f1;
      out.goals.for2 += f - f1;
      out.goals.against1 += a1;
      out.goals.against2 += a - a1;
    });
    return out;
  }

  /* League-wide: how often the half-time leader won, drew or lost, and goals by half. */
  function leagueGameState(matches) {
    var out = {
      games: 0,
      leaderWon: 0,
      leaderDrew: 0,
      leaderLost: 0,
      levelAtHt: 0,
      firstHalfGoals: 0,
      secondHalfGoals: 0,
    };
    matches.forEach(function (m) {
      if (halfTimeState(m, m.home) === null) return;
      out.games++;
      out.firstHalfGoals += m.hth + m.hta;
      out.secondHalfGoals += m.hg + m.ag - m.hth - m.hta;
      if (m.hth === m.hta) {
        out.levelAtHt++;
        return;
      }
      var leader = m.hth > m.hta ? m.home : m.away;
      var r = fullTimeResult(m, leader);
      if (r === "W") out.leaderWon++;
      else if (r === "D") out.leaderDrew++;
      else out.leaderLost++;
    });
    return out;
  }

  // ---------------------------------------------------------------- goals model

  /*
   * Attack and defence ratings by iterative fitting: a team's attack is the goals it
   * scored over the goals an average attack would have scored against the defences it
   * faced (and likewise for defence), with home advantage as a league-wide factor.
   *
   * Each team starts from a few games of prior form, so early results don't swing it to
   * extremes. With no other information that prior is league-average form. Given
   * pre-season Elo ratings (`elo`, {id: rating}), each team instead starts from the
   * strength its rating implies, and the prior counts for more games because it is
   * better informed.
   *
   * Also returns how uncertain each rating still is (attSd / defSd, on a log scale):
   * the prior's spread, narrowed by every goal scored (for attack) or conceded (for
   * defence). The simulation draws each run's ratings from that spread.
   */
  var PRIOR_GAMES = 4;
  var ELO_PRIOR_GAMES = 8;
  // Spread of true team strength (log scale) around the prior's guess: wide around the
  // league average, narrower around an Elo-based guess.
  var PRIOR_SPREAD = 0.25;
  var ELO_PRIOR_SPREAD = 0.18;
  // Log-goals edge per 100 Elo points, set so the goals model gives the same expected
  // result as the Elo formula (within 1% from 50 to 300 points apart).
  var ELO_GOALS = 0.45;

  /* Prior attack/defence multipliers from Elo ratings, or null if they say nothing. */
  function eloPrior(elo, ids) {
    if (!elo) return null;
    var known = ids.filter(function (id) {
      return typeof elo[id] === "number";
    });
    if (known.length < ids.length / 2) return null;
    var mean =
      known.reduce(function (s, id) {
        return s + elo[id];
      }, 0) / known.length;
    var att = {},
      def = {},
      spread = 0;
    ids.forEach(function (id) {
      var r = typeof elo[id] === "number" ? (elo[id] - mean) / 100 : 0;
      spread = Math.max(spread, Math.abs(r));
      att[id] = Math.exp(ELO_GOALS * r);
      def[id] = Math.exp(-ELO_GOALS * r);
    });
    // Everyone on the same rating (the league's first stored season): no information.
    return spread > 0 ? { att: att, def: def } : null;
  }

  function fitStrengths(played, ids, elo) {
    var prior = eloPrior(elo, ids);
    var priorGamesN = prior ? ELO_PRIOR_GAMES : PRIOR_GAMES;
    var spread = prior ? ELO_PRIOR_SPREAD : PRIOR_SPREAD;
    var games = played.length;
    var homeGoals = 0,
      awayGoals = 0;
    played.forEach(function (m) {
      homeGoals += m.hg;
      awayGoals += m.ag;
    });
    // Fall back to typical league numbers before enough games are in.
    var homeAvg = games >= 10 ? homeGoals / games : 1.5;
    var awayAvg = games >= 10 ? awayGoals / games : 1.2;
    var att = {},
      def = {};
    ids.forEach(function (id) {
      att[id] = prior ? prior.att[id] : 1;
      def[id] = prior ? prior.def[id] : 1;
    });
    var scored, conceded;
    for (var iter = 0; iter < 12; iter++) {
      scored = {};
      conceded = {};
      var expScored = {},
        expConceded = {};
      ids.forEach(function (id) {
        scored[id] = conceded[id] = 0;
        expScored[id] = expConceded[id] = 0;
      });
      played.forEach(function (m) {
        scored[m.home] += m.hg;
        conceded[m.home] += m.ag;
        scored[m.away] += m.ag;
        conceded[m.away] += m.hg;
        // What an average team would score / concede in this fixture.
        expScored[m.home] += homeAvg * def[m.away];
        expConceded[m.home] += awayAvg * att[m.away];
        expScored[m.away] += awayAvg * def[m.home];
        expConceded[m.away] += homeAvg * att[m.home];
      });
      var priorGoals = ((homeAvg + awayAvg) / 2) * priorGamesN;
      ids.forEach(function (id) {
        var pa = prior ? prior.att[id] : 1,
          pd = prior ? prior.def[id] : 1;
        att[id] = (scored[id] + priorGoals * pa) / (expScored[id] + priorGoals);
        def[id] =
          (conceded[id] + priorGoals * pd) / (expConceded[id] + priorGoals);
      });
      normalise(att, ids);
      normalise(def, ids);
    }
    // Uncertainty left in each rating: the prior's spread, narrowed by the goals seen.
    var attSd = {},
      defSd = {},
      priorInfo = 1 / (spread * spread);
    ids.forEach(function (id) {
      attSd[id] = 1 / Math.sqrt(priorInfo + scored[id]);
      defSd[id] = 1 / Math.sqrt(priorInfo + conceded[id]);
    });
    return {
      att: att,
      def: def,
      attSd: attSd,
      defSd: defSd,
      homeAvg: homeAvg,
      awayAvg: awayAvg,
      eloPrior: !!prior,
    };
  }

  function normalise(ratings, ids) {
    var mean =
      ids.reduce(function (s, id) {
        return s + ratings[id];
      }, 0) / ids.length;
    ids.forEach(function (id) {
      ratings[id] /= mean;
    });
  }

  function expectedGoals(fit, home, away) {
    return {
      home: fit.homeAvg * fit.att[home] * fit.def[away],
      away: fit.awayAvg * fit.att[away] * fit.def[home],
    };
  }

  var MAX_GOALS = 10;

  function poissonPmf(lambda) {
    var p = [Math.exp(-lambda)];
    for (var k = 1; k <= MAX_GOALS; k++) p.push((p[k - 1] * lambda) / k);
    return p;
  }

  /* Home win / draw / away win probabilities for a fixture. */
  function matchProbs(fit, home, away) {
    var xg = expectedGoals(fit, home, away);
    var ph = poissonPmf(xg.home),
      pa = poissonPmf(xg.away);
    var win = 0,
      draw = 0,
      loss = 0;
    for (var i = 0; i <= MAX_GOALS; i++) {
      for (var j = 0; j <= MAX_GOALS; j++) {
        var p = ph[i] * pa[j];
        if (i > j) win += p;
        else if (i === j) draw += p;
        else loss += p;
      }
    }
    var total = win + draw + loss;
    return {
      home: win / total,
      draw: draw / total,
      away: loss / total,
      xg: xg,
    };
  }

  /*
   * Expected points: for each game played, the points a side with the team's season-long
   * attack and defence would average in that fixture. Above actual points = results have
   * run below performance (and the other way round).
   */
  function expectedPoints(fit, played, ids) {
    var xpts = {};
    ids.forEach(function (id) {
      xpts[id] = 0;
    });
    played.forEach(function (m) {
      var p = matchProbs(fit, m.home, m.away);
      xpts[m.home] += 3 * p.home + p.draw;
      xpts[m.away] += 3 * p.away + p.draw;
    });
    return xpts;
  }

  // ---------------------------------------------------------------- simulation

  /* Small seeded generator (mulberry32), so a page shows the same odds on every load. */
  function rng(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* Standard normal draws (Box-Muller), two per pair of uniforms. */
  function gaussian(random) {
    var spare = null;
    return function () {
      if (spare !== null) {
        var z = spare;
        spare = null;
        return z;
      }
      var u = 1 - random(),
        v = random();
      var r = Math.sqrt(-2 * Math.log(u));
      spare = r * Math.sin(2 * Math.PI * v);
      return r * Math.cos(2 * Math.PI * v);
    };
  }

  function samplePoisson(random, expL) {
    var k = 0,
      p = random();
    while (p > expL) {
      p *= random();
      k++;
    }
    return k;
  }

  /*
   * Play the remaining fixtures `runs` times from the current table. Returns, per team:
   * the chance of each final position (posProb[0] = first), mean final points, and the
   * 10th/90th percentile of final points.
   */
  function simulate(fit, table, remaining, ids, runs, seed) {
    var random = rng(seed || 1);
    var n = ids.length;
    var index = {};
    ids.forEach(function (id, i) {
      index[id] = i;
    });
    var fixtures = remaining.map(function (m) {
      var xg = expectedGoals(fit, m.home, m.away);
      return { h: index[m.home], a: index[m.away], xh: xg.home, xa: xg.away };
    });
    // Each run plays the season with its own draw of every team's true strength, from
    // the uncertainty the fit reports: a team's luck in one game is not independent of
    // the next if its rating was wrong all along.
    var attSd = new Float64Array(n),
      defSd = new Float64Array(n),
      attMul = new Float64Array(n),
      defMul = new Float64Array(n);
    ids.forEach(function (id, i) {
      attSd[i] = fit.attSd ? fit.attSd[id] : 0;
      defSd[i] = fit.defSd ? fit.defSd[id] : 0;
    });
    var normal = gaussian(random);
    var basePts = new Float64Array(n),
      baseGd = new Float64Array(n),
      baseGf = new Float64Array(n);
    ids.forEach(function (id, i) {
      var row = table[id] || { pts: 0, gd: 0, gf: 0 };
      basePts[i] = row.pts;
      baseGd[i] = row.gd;
      baseGf[i] = row.gf;
    });
    var maxPts = 0;
    for (var b = 0; b < n; b++) maxPts = Math.max(maxPts, basePts[b]);
    var ptsSize = maxPts + fixtures.length * 3 + 1;
    var posCount = [],
      ptsHist = [];
    for (var i = 0; i < n; i++) {
      posCount.push(new Float64Array(n));
      ptsHist.push(new Float64Array(ptsSize));
    }
    var pts = new Float64Array(n),
      gd = new Float64Array(n),
      gf = new Float64Array(n),
      jitter = new Float64Array(n);
    var order = [];
    for (i = 0; i < n; i++) order.push(i);
    var cmp = function (x, y) {
      return (
        pts[y] - pts[x] ||
        gd[y] - gd[x] ||
        gf[y] - gf[x] ||
        jitter[y] - jitter[x]
      );
    };
    for (var run = 0; run < runs; run++) {
      pts.set(basePts);
      gd.set(baseGd);
      gf.set(baseGf);
      // Lognormal draws with mean 1, so the average run keeps the fitted ratings.
      for (i = 0; i < n; i++) {
        attMul[i] = Math.exp(attSd[i] * normal() - (attSd[i] * attSd[i]) / 2);
        defMul[i] = Math.exp(defSd[i] * normal() - (defSd[i] * defSd[i]) / 2);
      }
      for (var f = 0; f < fixtures.length; f++) {
        var fx = fixtures[f];
        var hg = samplePoisson(
            random,
            Math.exp(-fx.xh * attMul[fx.h] * defMul[fx.a]),
          ),
          ag = samplePoisson(
            random,
            Math.exp(-fx.xa * attMul[fx.a] * defMul[fx.h]),
          );
        gf[fx.h] += hg;
        gf[fx.a] += ag;
        gd[fx.h] += hg - ag;
        gd[fx.a] += ag - hg;
        if (hg > ag) pts[fx.h] += 3;
        else if (hg < ag) pts[fx.a] += 3;
        else {
          pts[fx.h] += 1;
          pts[fx.a] += 1;
        }
      }
      for (i = 0; i < n; i++) jitter[i] = random();
      order.sort(cmp);
      for (var pos = 0; pos < n; pos++) posCount[order[pos]][pos]++;
      for (i = 0; i < n; i++) ptsHist[i][pts[i]]++;
    }
    var out = {};
    ids.forEach(function (id, idx) {
      var hist = ptsHist[idx];
      var mean = 0;
      for (var p = 0; p < ptsSize; p++) mean += p * hist[p];
      out[id] = {
        posProb: Array.from(posCount[idx], function (c) {
          return c / runs;
        }),
        meanPts: mean / runs,
        lowPts: percentile(hist, runs, 0.1),
        highPts: percentile(hist, runs, 0.9),
      };
    });
    return out;
  }

  function percentile(hist, total, q) {
    var target = total * q,
      seen = 0;
    for (var p = 0; p < hist.length; p++) {
      seen += hist[p];
      if (seen >= target) return p;
    }
    return hist.length - 1;
  }

  var api = {
    halfTimeState: halfTimeState,
    teamGameState: teamGameState,
    leagueGameState: leagueGameState,
    fitStrengths: fitStrengths,
    matchProbs: matchProbs,
    expectedPoints: expectedPoints,
    simulate: simulate,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else global.FootballModels = api;
})(typeof window !== "undefined" ? window : this);
