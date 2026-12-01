/* Selection test: do the ranking rules pick low-overlap layouts among layouts no earlier test has seen?
 *
 *   node experiments/selection-test/make_pools.cjs
 *
 * Builds new layouts with the generator of experiments/weighted-ranking/ and ranks them, before any morph
 * score exists. Two grids, with settings and seeds that no earlier experiment used:
 *
 *   Fixed NYU grid   Noise 0.05, 0.1, 0.2, 0.4 x Transform 0.1, 0.3, 0.5, 0.7, 0.9 x seeds 11 to 14
 *   Generated grid   the same, with Smooth 20, Shift none, flat-side
 *
 * Four pools: on each grid, all its layouts (mixed) and its Noise 0.05 layouts alone (good).
 *
 * Four candidate rules, each a scale and a set of weights for the five score terms:
 *
 *   fixed scale        every term divided by its reference value of the map (collection.js of
 *                      experiments/weighted-ranking/, as it is now)
 *   rescaled in pool   every term from 0 (best layout of the pool) to 1 (worst); a term that is the
 *                      same for every layout of the pool is left out (the rule before that)
 *   equal weights      1 for every term
 *   Orientation 3      3 for Orientation, 1 for the others
 *
 * Two references that are not candidates: Orientation alone, and what three layouts drawn at random
 * would give.
 *
 * For every pool and rule this writes the three layouts ranked first (picks.csv), and the same after
 * three layouts are added to the pool that should not matter: the original NYU map and two layouts at
 * Noise 0.8. It also writes the layouts for the morph viewer (fixed_layouts.json,
 * generated_layouts.json) and a manifest with every layout's terms.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const RANKING = path.join(ROOT, 'experiments', 'weighted-ranking');
const Jobs = require(path.join(RANKING, 'jobs.js'));
const Collection = require(path.join(RANKING, 'collection.js'));
const Engine = require(path.join(RANKING, 'engine.js'));
const Importer = require(path.join(ROOT, 'layout-import.js'));
const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'hex-layouts', 'data.json'), 'utf8'));
const ids = data.regions.map(r => String(r.id));
const KEYS = Collection.terms.map(term => term.key);

const NOISE = [0.05, 0.1, 0.2, 0.4], TRANSFORM = [0.1, 0.3, 0.5, 0.7, 0.9], SEEDS = [11, 12, 13, 14];
const GOOD = 0.05;                 // the Noise level of the good pools
const EXTRA_NOISE = 0.8, PICKS = 3;
const WEIGHTS = {
  'equal weights': Object.fromEntries(KEYS.map(key => [key, 1])),
  'Orientation 3': Object.fromEntries(KEYS.map(key => [key, key === 'angle' ? 3 : 1]))
};
const ORIENTATION_ALONE = Object.fromEntries(KEYS.map(key => [key, key === 'angle' ? 1 : 0]));
const token = x => String(x).replace('.', 'p');
const parameters = (grid, noise, transform, seed) => grid === 'fixed'
  ? {mode: 'nyu-fixed', noise, transform, seed}
  : {noise, transform, smooth: 20, shift: 'none', shape: 'flat-side', seed};

// The two scales. Each returns one score per layout of the pool; lower is better.
function fixedScale(pool, weights) { return pool.map(layout => Collection.score(layout, weights)); }
function rescaledInPool(pool, weights) {
  const raw = pool.map(layout => Collection.termValues(layout));
  const low = {}, high = {};
  for (const key of KEYS) { low[key] = Math.min(...raw.map(v => v[key])); high[key] = Math.max(...raw.map(v => v[key])); }
  return raw.map(v => {
    let total = 0, weightSum = 0;
    for (const key of KEYS) {
      if (!(high[key] > low[key])) continue;
      total += weights[key] * (v[key] - low[key]) / (high[key] - low[key]);
      weightSum += weights[key];
    }
    return weightSum > 0 ? total / weightSum : 0;
  });
}
const SCALES = {'fixed scale': fixedScale, 'rescaled in pool': rescaledInPool};
// Layouts in rank order: lowest score first, ties in the order the layouts were made.
function ranked(pool, scores) { return pool.map((layout, i) => ({layout, score: scores[i], i})).sort((a, b) => a.score - b.score || a.i - b.i); }

const layouts = {fixed: [], generated: []}, extras = {fixed: [], generated: []}, rejected = [];
for (const grid of ['fixed', 'generated']) {
  for (const noise of NOISE) for (const transform of TRANSFORM) for (const seed of SEEDS) {
    const id = `${grid === 'fixed' ? 'fixed' : 'gen'}-n${token(noise)}-t${token(transform)}-s${seed}`;
    try { layouts[grid].push(Object.assign(Jobs.runOne(data, parameters(grid, noise, transform, seed)), {id, noise, transform, seed})); }
    catch (error) { rejected.push(`${id}: ${error.message}`); }
  }
  // Two layouts at high Noise for the pool check. A seed the generator rejects is skipped for the next one.
  for (let seed = SEEDS[0]; extras[grid].length < 2 && seed < SEEDS[0] + 20; seed++) {
    const id = `${grid === 'fixed' ? 'fixed' : 'gen'}-n${token(EXTRA_NOISE)}-t0p5-s${seed}`;
    try { extras[grid].push(Object.assign(Jobs.runOne(data, parameters(grid, EXTRA_NOISE, 0.5, seed)), {id, noise: EXTRA_NOISE, transform: 0.5, seed})); }
    catch (error) { rejected.push(`${id}: ${error.message}`); }
  }
  const signatures = new Set(layouts[grid].map(layout => layout.signature));
  console.log(`${grid}: ${layouts[grid].length} layouts, ${signatures.size} different assignments, ${extras[grid].length} at Noise ${EXTRA_NOISE} for the pool check`);
}
for (const line of rejected) console.log(`rejected ${line}`);
const nyu = Object.assign(Jobs.originalNyu(data), {id: 'NYU', noise: '', transform: '', seed: ''});

const pools = [];
for (const grid of ['fixed', 'generated']) {
  pools.push({name: `${grid}-mixed`, grid, layouts: layouts[grid]});
  pools.push({name: `${grid}-good`, grid, layouts: layouts[grid].filter(layout => layout.noise === GOOD)});
}

// ---------------------------------------------------------------- picks, before any morph score
const picks = [['pool', 'pool_size', 'scale', 'weights', 'candidate', 'rank', 'layout', 'score', 'with_extras_layout', 'with_extras_score']];
const rules = [];
for (const scale of Object.keys(SCALES)) for (const weights of Object.keys(WEIGHTS)) rules.push({scale, weights, candidate: 1});
rules.push({scale: 'fixed scale', weights: 'Orientation alone', candidate: 0});
for (const pool of pools) {
  const more = [...pool.layouts, nyu, ...extras[pool.grid]];
  console.log(`\n${pool.name}: ${pool.layouts.length} layouts`);
  for (const rule of rules) {
    const weights = WEIGHTS[rule.weights] || ORIENTATION_ALONE;
    const first = ranked(pool.layouts, SCALES[rule.scale](pool.layouts, weights)).slice(0, PICKS);
    const after = ranked(more, SCALES[rule.scale](more, weights)).slice(0, PICKS);
    first.forEach((entry, k) => picks.push([pool.name, pool.layouts.length, rule.scale, rule.weights, rule.candidate, k + 1, entry.layout.id, entry.score.toFixed(5),
      after[k].layout.id, after[k].score.toFixed(5)]));
    const same = first.every((entry, k) => entry.layout.id === after[k].layout.id);
    console.log(`  ${rule.scale.padEnd(17)} ${rule.weights.padEnd(18)} ${first.map(entry => entry.layout.id).join(', ')}` +
      (same ? '' : `   with the three extra layouts: ${after.map(entry => entry.layout.id).join(', ')}`));
  }
}
fs.writeFileSync(path.join(__dirname, 'picks.csv'), picks.map(row => row.join(',')).join('\n') + '\n');

// Chance: the sum of the overlap ranks of three layouts drawn at random from a pool of n. The threshold is the
// largest sum that at most 5% of all draws reach.
function chance(n) {
  const counts = new Map();
  let total = 0;
  for (let a = 1; a <= n; a++) for (let b = a + 1; b <= n; b++) for (let c = b + 1; c <= n; c++) { counts.set(a + b + c, (counts.get(a + b + c) || 0) + 1); total++; }
  let cumulative = 0, threshold = 0, share = 0;
  for (const sum of [...counts.keys()].sort((x, y) => x - y)) {
    if ((cumulative + counts.get(sum)) / total > 0.05) break;
    cumulative += counts.get(sum); threshold = sum; share = cumulative / total;
  }
  return {threshold, share};
}
console.log('');
for (const pool of pools) {
  const c = chance(pool.layouts.length);
  console.log(`${pool.name}: three random layouts have a rank sum of ${c.threshold} or less in ${(100 * c.share).toFixed(1)}% of draws (mean rank ${(c.threshold / 3).toFixed(1)} of ${pool.layouts.length})`);
}

// ---------------------------------------------------------------- files
const manifest = [['id', 'grid', 'noise', 'transform', 'seed', 'pools', ...KEYS, ...KEYS.map(key => 'scaled_' + key)]];
for (const grid of ['fixed', 'generated']) for (const layout of [...layouts[grid], ...extras[grid], ...(grid === 'fixed' ? [nyu] : [])]) {
  const raw = Collection.termValues(layout), scaled = Collection.scaledValues(layout);
  const member = pools.filter(pool => pool.layouts.includes(layout)).map(pool => pool.name).join(' ') || 'pool check only';
  manifest.push([layout.id, grid, layout.noise, layout.transform, layout.seed, member, ...KEYS.map(key => +raw[key].toFixed(6)), ...KEYS.map(key => +scaled[key].toFixed(6))]);
}
fs.writeFileSync(path.join(__dirname, 'layouts_manifest.csv'), manifest.map(row => row.join(',')).join('\n') + '\n');

for (const grid of ['fixed', 'generated']) {
  const candidates = [...layouts[grid], ...extras[grid]].map((layout, index) => ({
    rank: index + 1, id: layout.id, mode: layout.mode, parameters: layout.parameters, metrics: layout.metrics, stateMetrics: layout.stateMetrics,
    scoreReference: layout.scoreReference, cells: layout.cells, grid: layout.grid, step: layout.step, radius: layout.radius, referenceStep: layout.referenceStep
  }));
  const payload = {format: 'hex-layout-lab-v2', mode: grid === 'fixed' ? 'nyu-fixed' : 'generated', algorithm: Engine.version, exportedAt: new Date().toISOString(),
    source: data.metadata, exportScope: 'all', exportedCount: candidates.length, completed: candidates.length, total: candidates.length, incomplete: false,
    failures: [], nyuTarget: grid === 'fixed' ? data.nyuTarget : undefined, candidates};
  if (Importer.parse(payload, ids).length !== candidates.length) throw new Error('The importer did not accept every layout.');
  fs.writeFileSync(path.join(__dirname, `${grid}_layouts.json`), JSON.stringify(payload));
}
console.log('\nwrote picks.csv, layouts_manifest.csv, fixed_layouts.json and generated_layouts.json');
