/*
 * The projection for the football page, kept apart from the drawing in projection.js: a goals
 * model of each team's attack and defence, expected points, and a Monte Carlo projection
 * of the rest of the season. (The season's facts, half-time game state among them, come
 * precomputed in the season payload.)
 *
 * Pure functions over plain match objects ({home, away, hg, ag}); `make test-js` tests them.
 */

/**
 * @typedef {number} Id  A team's id.
 * @typedef {Record<Id, number>} PerTeam
 * @typedef {{home: Id, away: Id}} Fixture
 * @typedef {Fixture & {hg: number, ag: number}} Result
 * @typedef {{att: PerTeam, def: PerTeam, attSd?: PerTeam, defSd?: PerTeam,
 *   homeAvg: number, awayAvg: number, eloPrior?: boolean}} Fit
 * @typedef {{posProb: number[], meanPts: number, lowPts: number, highPts: number}} Outlook
 */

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
const PRIOR_GAMES = 4;
const ELO_PRIOR_GAMES = 8;
// Spread of true team strength (log scale) around the prior's guess: wide around the
// league average, narrower around an Elo-based guess.
const PRIOR_SPREAD = 0.25;
const ELO_PRIOR_SPREAD = 0.18;
// Log-goals edge per 100 Elo points between two teams, set so the goals model gives the
// same expected result as the Elo formula (within 1% from 50 to 300 points apart).
const ELO_GOALS = 0.45;

/* Prior attack/defence multipliers from Elo ratings, or null if they say nothing. */
/** @param {PerTeam | null | undefined} elo @param {Id[]} ids */
function eloPrior(elo, ids) {
  if (!elo) return null;
  const known = ids.filter((id) => typeof elo[id] === "number");
  if (known.length < ids.length / 2) return null;
  const mean = known.reduce((s, id) => s + elo[id], 0) / known.length;
  /** @type {PerTeam} */
  const att = {};
  /** @type {PerTeam} */
  const def = {};
  let spread = 0;
  ids.forEach((id) => {
    const r = typeof elo[id] === "number" ? (elo[id] - mean) / 100 : 0;
    spread = Math.max(spread, Math.abs(r));
    // Half each: a side's goals come from its attack times the other's defence, so the two
    // teams' halves add up to the whole edge.
    att[id] = Math.exp((ELO_GOALS / 2) * r);
    def[id] = Math.exp((-ELO_GOALS / 2) * r);
  });
  // Everyone on the same rating (the league's first stored season): no information.
  return spread > 0 ? { att: att, def: def } : null;
}

/** @param {Result[]} played @param {Id[]} ids @param {PerTeam | null} [elo] @returns {Fit} */
export function fitStrengths(played, ids, elo) {
  const prior = eloPrior(elo, ids);
  const priorGamesN = prior ? ELO_PRIOR_GAMES : PRIOR_GAMES;
  const spread = prior ? ELO_PRIOR_SPREAD : PRIOR_SPREAD;
  const games = played.length;
  let homeGoals = 0,
    awayGoals = 0;
  played.forEach((m) => {
    homeGoals += m.hg;
    awayGoals += m.ag;
  });
  // Fall back to typical league numbers before enough games are in.
  const homeAvg = games >= 10 ? homeGoals / games : 1.5;
  const awayAvg = games >= 10 ? awayGoals / games : 1.2;
  /** @type {PerTeam} */
  const att = {};
  /** @type {PerTeam} */
  const def = {};
  ids.forEach((id) => {
    att[id] = prior ? prior.att[id] : 1;
    def[id] = prior ? prior.def[id] : 1;
  });
  /** @type {PerTeam} */
  let scored = {};
  /** @type {PerTeam} */
  let conceded = {};
  for (let iter = 0; iter < 12; iter++) {
    scored = {};
    conceded = {};
    /** @type {PerTeam} */
    const expScored = {};
    /** @type {PerTeam} */
    const expConceded = {};
    ids.forEach((id) => {
      scored[id] = conceded[id] = 0;
      expScored[id] = expConceded[id] = 0;
    });
    played.forEach((m) => {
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
    const priorGoals = ((homeAvg + awayAvg) / 2) * priorGamesN;
    ids.forEach((id) => {
      const pa = prior ? prior.att[id] : 1,
        pd = prior ? prior.def[id] : 1;
      att[id] = (scored[id] + priorGoals * pa) / (expScored[id] + priorGoals);
      def[id] =
        (conceded[id] + priorGoals * pd) / (expConceded[id] + priorGoals);
    });
    normalise(att, ids);
    normalise(def, ids);
  }
  // Uncertainty left in each rating: the prior's spread, narrowed by the goals seen.
  /** @type {PerTeam} */
  const attSd = {};
  /** @type {PerTeam} */
  const defSd = {};
  const priorInfo = 1 / (spread * spread);
  ids.forEach((id) => {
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

/** @param {PerTeam} ratings @param {Id[]} ids */
function normalise(ratings, ids) {
  const mean = ids.reduce((s, id) => s + ratings[id], 0) / ids.length;
  ids.forEach((id) => {
    ratings[id] /= mean;
  });
}

/** @param {Fit} fit @param {Id} home @param {Id} away */
function expectedGoals(fit, home, away) {
  return {
    home: fit.homeAvg * fit.att[home] * fit.def[away],
    away: fit.awayAvg * fit.att[away] * fit.def[home],
  };
}

const MAX_GOALS = 10;

/** @param {number} lambda */
function poissonPmf(lambda) {
  const p = [Math.exp(-lambda)];
  for (let k = 1; k <= MAX_GOALS; k++) p.push((p[k - 1] * lambda) / k);
  return p;
}

/* Home win / draw / away win probabilities for a fixture. */
/** @param {Fit} fit @param {Id} home @param {Id} away */
export function matchProbs(fit, home, away) {
  const xg = expectedGoals(fit, home, away);
  const ph = poissonPmf(xg.home),
    pa = poissonPmf(xg.away);
  let win = 0,
    draw = 0,
    loss = 0;
  for (let i = 0; i <= MAX_GOALS; i++) {
    for (let j = 0; j <= MAX_GOALS; j++) {
      const p = ph[i] * pa[j];
      if (i > j) win += p;
      else if (i === j) draw += p;
      else loss += p;
    }
  }
  const total = win + draw + loss;
  return {
    home: win / total,
    draw: draw / total,
    away: loss / total,
    xg: xg,
  };
}

/*
 * Expected points: for each game played, the points a side with the team's season-long
 * attack and defence would average in that fixture. Above the points won = results have
 * run below performance (and the other way round).
 */
/** @param {Fit} fit @param {Result[]} played @param {Id[]} ids */
export function expectedPoints(fit, played, ids) {
  /** @type {PerTeam} */
  const xpts = {};
  ids.forEach((id) => {
    xpts[id] = 0;
  });
  played.forEach((m) => {
    const p = matchProbs(fit, m.home, m.away);
    xpts[m.home] += 3 * p.home + p.draw;
    xpts[m.away] += 3 * p.away + p.draw;
  });
  return xpts;
}

// ---------------------------------------------------------------- simulation

/* Small seeded generator (mulberry32), so a page shows the same odds on every load. */
/** @param {number} seed */
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* Standard normal draws (Box-Muller), two per pair of uniforms. */
/** @param {() => number} random @returns {() => number} */
function gaussian(random) {
  /** @type {number | null} */
  let spare = null;
  return () => {
    if (spare !== null) {
      const z = spare;
      spare = null;
      return z;
    }
    const u = 1 - random(),
      v = random();
    const r = Math.sqrt(-2 * Math.log(u));
    spare = r * Math.sin(2 * Math.PI * v);
    return r * Math.cos(2 * Math.PI * v);
  };
}

/** @param {() => number} random @param {number} expL */
function samplePoisson(random, expL) {
  let k = 0,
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
/**
 * @param {Fit} fit
 * @param {Record<Id, {pts: number, gd: number, gf: number}>} table
 * @param {Fixture[]} remaining
 * @param {Id[]} ids
 * @param {number} runs
 * @param {number} [seed]
 * @returns {Record<Id, Outlook>}
 */
export function simulate(fit, table, remaining, ids, runs, seed) {
  const random = rng(seed || 1);
  const n = ids.length;
  /** @type {Record<Id, number>} */
  const index = {};
  ids.forEach((id, i) => {
    index[id] = i;
  });
  const fixtures = remaining.map((m) => {
    const xg = expectedGoals(fit, m.home, m.away);
    return { h: index[m.home], a: index[m.away], xh: xg.home, xa: xg.away };
  });
  // Each run plays the season with its own draw of every team's true strength, from
  // the uncertainty the fit reports: a team's luck in one game is not independent of
  // the next if its rating was wrong all along.
  const attSd = new Float64Array(n),
    defSd = new Float64Array(n),
    attMul = new Float64Array(n),
    defMul = new Float64Array(n);
  ids.forEach((id, i) => {
    attSd[i] = fit.attSd ? fit.attSd[id] : 0;
    defSd[i] = fit.defSd ? fit.defSd[id] : 0;
  });
  const normal = gaussian(random);
  const basePts = new Float64Array(n),
    baseGd = new Float64Array(n),
    baseGf = new Float64Array(n);
  ids.forEach((id, i) => {
    const row = table[id] || { pts: 0, gd: 0, gf: 0 };
    basePts[i] = row.pts;
    baseGd[i] = row.gd;
    baseGf[i] = row.gf;
  });
  // Counted from the lowest total now, which can be below zero.
  const least = Math.min(...basePts);
  const ptsSize = Math.max(...basePts) - least + fixtures.length * 3 + 1;
  /** @type {Float64Array[]} */
  const posCount = [];
  /** @type {Float64Array[]} */
  const ptsHist = [];
  for (let i = 0; i < n; i++) {
    posCount.push(new Float64Array(n));
    ptsHist.push(new Float64Array(ptsSize));
  }
  const pts = new Float64Array(n),
    gd = new Float64Array(n),
    gf = new Float64Array(n),
    jitter = new Float64Array(n);
  const order = [];
  for (let i = 0; i < n; i++) order.push(i);
  /** @type {(x: number, y: number) => number} */
  const cmp = (x, y) =>
    pts[y] - pts[x] || gd[y] - gd[x] || gf[y] - gf[x] || jitter[y] - jitter[x];
  for (let run = 0; run < runs; run++) {
    pts.set(basePts);
    gd.set(baseGd);
    gf.set(baseGf);
    // Lognormal draws with mean 1, so the average run keeps the fitted ratings.
    for (let i = 0; i < n; i++) {
      attMul[i] = Math.exp(attSd[i] * normal() - (attSd[i] * attSd[i]) / 2);
      defMul[i] = Math.exp(defSd[i] * normal() - (defSd[i] * defSd[i]) / 2);
    }
    for (let f = 0; f < fixtures.length; f++) {
      const fx = fixtures[f];
      const hg = samplePoisson(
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
    for (let i = 0; i < n; i++) jitter[i] = random();
    order.sort(cmp);
    for (let pos = 0; pos < n; pos++) posCount[order[pos]][pos]++;
    for (let i = 0; i < n; i++) ptsHist[i][pts[i] - least]++;
  }
  /** @type {Record<Id, Outlook>} */
  const out = {};
  ids.forEach((id, idx) => {
    const hist = ptsHist[idx];
    let mean = 0;
    for (let p = 0; p < ptsSize; p++) mean += p * hist[p];
    out[id] = {
      posProb: Array.from(posCount[idx], (c) => c / runs),
      meanPts: least + mean / runs,
      lowPts: least + percentile(hist, runs, 0.1),
      highPts: least + percentile(hist, runs, 0.9),
    };
  });
  return out;
}

/** @param {Float64Array} hist @param {number} total @param {number} q */
function percentile(hist, total, q) {
  let target = total * q,
    seen = 0;
  for (let p = 0; p < hist.length; p++) {
    seen += hist[p];
    if (seen >= target) return p;
  }
  return hist.length - 1;
}
