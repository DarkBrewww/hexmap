/* The ranking score on its fixed scale, compared with a rescaling over the ranked layouts.
 *
 *   node scale-check.cjs
 *
 * The score used to rescale every term from 0 (best layout in the pool) to 1 (worst). It now divides
 * every term by a reference value of the map, so a layout's score does not depend on the other
 * layouts. This script runs both rules on stored layouts:
 *
 *   1. the 126 district candidates of ../fixed-grid-overlap/ and the NYU map, all on the NYU grid,
 *      in pools of different sizes;
 *   2. five layouts of evidence/ that the generator can rebuild, on three grids.
 *
 * The fixed scale is the code of collection.js itself; the old rule is written out here.
 * scale-check-output.txt is what this prints.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..');
const Jobs = require('./jobs.js');
const Collection = require('./collection.js');
const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'hex-layouts', 'data.json'), 'utf8'));
const KEYS = Collection.terms.map(term => term.key);
const LABEL = Object.fromEntries(Collection.terms.map(term => [term.key, term.label]));
const DRAWS = 20000;

function table(file) {
  const [header, ...lines] = fs.readFileSync(path.join(ROOT, file), 'utf8').trim().split(/\r?\n/);
  const names = header.split(',');
  return lines.map(line => Object.fromEntries(line.split(',').map((cell, i) => [names[i], cell])));
}
function random(seed) {
  return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
// Weights drawn evenly from all sets of nonnegative weights that add up to 1.
function weightSets() {
  const next = random(1), sets = [];
  for (let i = 0; i < DRAWS; i++) {
    const e = KEYS.map(() => -Math.log(1 - next())), total = e.reduce((a, b) => a + b, 0);
    sets.push(e.map(x => x / total));
  }
  return sets;
}
const SETS = weightSets();

// The old rule: every term from 0 (best in the pool) to 1 (worst); terms that are constant in the pool are left out.
function rescaledOverPool(pool) {
  const raw = pool.map(layout => Collection.termValues(layout));
  const low = {}, high = {};
  for (const key of KEYS) { low[key] = Math.min(...raw.map(v => v[key])); high[key] = Math.max(...raw.map(v => v[key])); }
  return raw.map(v => KEYS.map(key => high[key] > low[key] ? (v[key] - low[key]) / (high[key] - low[key]) : 0));
}
// The new rule: every term on its fixed scale.
const fixedScale = pool => pool.map(layout => { const v = Collection.scaledValues(layout); return KEYS.map(key => v[key]); });

// For every weight set, the layout with the lowest weighted sum. Returns the winners' ids.
function winners(pool, values) {
  return SETS.map(w => {
    let best = Infinity, at = -1;
    for (let i = 0; i < pool.length; i++) {
      let sum = 0;
      for (let k = 0; k < w.length; k++) sum += w[k] * values[i][k];
      if (sum < best - 1e-12) { best = sum; at = i; }
    }
    return pool[at].id;
  });
}
const shares = won => { const out = new Map(); for (const id of won) out.set(id, (out.get(id) || 0) + 1 / won.length); return out; };
const median = list => { const v = [...list].sort((a, b) => a - b); return v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2; };
const pct = x => (100 * x).toFixed(1) + '%';

// ---------------------------------------------------------------- 1. the candidates on the NYU grid
const nyu = Object.assign(Jobs.originalNyu(data), {id: 'NYU', noise: null});
nyu.overlap = Number(table('experiments/fixed-grid-overlap/candidates-metrics/layout_metrics.csv').find(r => r.layout === 'NYU').linear_overlap_peak);
const candidates = table('experiments/fixed-grid-overlap/results/candidates_table.csv').map(r => ({
  id: r.layout, noise: Number(r.noise), overlap: Number(r.linear_overlap_peak),
  diagnostics: {originalDisplacementMean: Number(r.original_movement)},
  metrics: {adjacency: Number(r.adjacency), angle: Number(r.angle), roughness: nyu.metrics.roughness},
  stateMetrics: {statesSplit: Array(Number(r.states_split)).fill('')},
  scoreReference: nyu.scoreReference
}));
// The stored terms are those the generator computes: check one layout.
{
  const rebuilt = Collection.termValues(Jobs.runOne(data, {mode: 'nyu-fixed', noise: 0, transform: 1, seed: 42}));
  const stored = Collection.termValues(candidates.find(c => c.id === 'fixed-n0-t1'));
  for (const key of KEYS) if (Math.abs(rebuilt[key] - stored[key]) > 1e-5 * Math.max(1, Math.abs(rebuilt[key]))) throw new Error(`fixed-n0-t1 ${key}: stored ${stored[key]}, rebuilt ${rebuilt[key]}`);
}
const reference = nyu.scoreReference;
console.log(`Reference values of the map: Original movement ${reference.originalMovement.toFixed(3)} reference steps, Adjacency ${reference.adjacency}, ` +
  `Orientation ${reference.angle.toFixed(4)} rad, States split ${reference.statesSplit}; Roughness r is scored as r / (1 + r)`);

const pools = [
  ['Noise 0 and 0.05', candidates.filter(c => c.noise <= 0.05)],
  ['Noise up to 0.1', candidates.filter(c => c.noise <= 0.1)],
  ['Noise up to 0.2', candidates.filter(c => c.noise <= 0.2)],
  [`All ${candidates.length} layouts`, candidates],
  [`All ${candidates.length} and the NYU map`, [...candidates, nyu]]
];
const rules = [['rescaled over the pool', rescaledOverPool], ['fixed scale', fixedScale]];
const overlapOf = new Map([...candidates, nyu].map(c => [c.id, c.overlap]));
const noiseOf = new Map(candidates.map(c => [c.id, c.noise]));
console.log(`\n1. ${candidates.length} candidates on the NYU grid, ${DRAWS} weight sets over ${KEYS.length} terms`);
for (const [rule, scale] of rules) {
  const full = winners(candidates, scale(candidates));
  const share = shares(full), picked = full.map(id => overlapOf.get(id));
  const top = [...share].sort((a, b) => b[1] - a[1]);
  console.log(`\n   ${rule}`);
  console.log(`   ${share.size} different winners; most frequent: ${top.slice(0, 4).map(([id, s]) => `${id} ${pct(s)}`).join(', ')}`);
  console.log(`   Linear overlap peak of the pick: median ${median(picked).toFixed(2)}%, highest ${Math.max(...picked).toFixed(2)}%; highest Noise of a winner ${Math.max(...top.map(([id]) => noiseOf.get(id)))}`);
  const equal = Collection.terms.map(() => 1 / KEYS.length), values = scale(candidates);
  let best = 0;
  values.forEach((v, i) => { if (v.reduce((a, x, k) => a + x * equal[k], 0) < values[best].reduce((a, x, k) => a + x * equal[k], 0) - 1e-12) best = i; });
  console.log(`   equal weights pick ${candidates[best].id} (Linear overlap peak ${candidates[best].overlap.toFixed(2)}%)`);
  console.log('   pool | layouts | different winners | same winner as in all | changed although the earlier winner is still there and the winner is not new');
  for (const [name, pool] of pools) {
    const won = winners(pool, scale(pool)), ids = new Set(pool.map(c => c.id)), inFull = new Set(candidates.map(c => c.id));
    const same = won.filter((id, i) => id === full[i]).length / DRAWS;
    // A change that the pool cannot explain: the earlier winner is in this pool, and the new winner was in the full set too.
    const unexplained = won.filter((id, i) => id !== full[i] && ids.has(full[i]) && inFull.has(id)).length / DRAWS;
    console.log(`   ${name.padEnd(26)} | ${String(pool.length).padStart(3)} | ${String(new Set(won).size).padStart(2)} | ${pct(same).padStart(6)} | ${pct(unexplained).padStart(6)}` +
      (ids.has('NYU') ? ` | NYU map wins ${pct(won.filter(id => id === 'NYU').length / DRAWS)}` : ''));
  }
}
// How far each term can move the score on the fixed scale: its range over the candidates.
const scaled = candidates.map(c => Collection.scaledValues(c));
console.log('\n   Range of each scaled term over the candidates (the rescaling over the pool makes every range 1):');
for (const key of KEYS) {
  const v = scaled.map(s => s[key]);
  console.log(`   ${LABEL[key].padEnd(18)} ${Math.min(...v).toFixed(3)} to ${Math.max(...v).toFixed(3)}  (range ${(Math.max(...v) - Math.min(...v)).toFixed(3)}); NYU map ${Collection.scaledValues(nyu)[key].toFixed(3)}`);
}
const scores = candidates.map(c => Collection.score(c));
console.log(`   Score with equal weights: ${Math.min(...scores).toFixed(3)} to ${Math.max(...scores).toFixed(3)}; NYU map ${Collection.score(nyu).toFixed(3)}`);

// ---------------------------------------------------------------- 2. five layouts on three grids
const evidence = new Map(table('evidence/layout_metrics.csv').map(r => [r.layout, Number(r.linear_overlap_peak)]));
const five = [
  ['NYU', () => Jobs.originalNyu(data)],
  ['fixed-n0p1-t1', () => Jobs.runOne(data, {mode: 'nyu-fixed', noise: .1, transform: 1, seed: 42})],
  ['fixed-n0-t0p6', () => Jobs.runOne(data, {mode: 'nyu-fixed', noise: 0, transform: .6, seed: 42})],
  ['gen-n0-t0p3-s10-none', () => Jobs.runOne(data, {mode: 'generated', noise: 0, transform: .3, smooth: 10, shift: 'none', shape: 'flat-side', seed: 42})],
  ['gen-n0p05-t1-s40-y', () => Jobs.runOne(data, {mode: 'generated', noise: .05, transform: 1, smooth: 40, shift: 'y', shape: 'flat-side', seed: 42})]
].map(([id, build]) => Object.assign(build(), {id, overlap: evidence.get(id)}));
console.log('\n2. Five layouts of evidence/ on three grids');
console.log(`   layout | ${KEYS.map(key => LABEL[key]).join(' | ')} | score, equal weights | wins: rescaled over the pool | wins: fixed scale | Linear overlap peak`);
const wonFive = Object.fromEntries(rules.map(([rule, scale]) => [rule, shares(winners(five, scale(five)))]));
for (const layout of five) {
  const v = Collection.scaledValues(layout);
  console.log(`   ${layout.id.padEnd(22)} | ${KEYS.map(key => v[key].toFixed(3)).join(' | ')} | ${Collection.score(layout).toFixed(3)} | ` +
    `${pct(wonFive['rescaled over the pool'].get(layout.id) || 0).padStart(6)} | ${pct(wonFive['fixed scale'].get(layout.id) || 0).padStart(6)} | ${layout.overlap.toFixed(2)}%`);
}
const withoutNyu = five.filter(layout => layout.id !== 'NYU');
for (const [rule, scale] of rules) {
  const before = winners(withoutNyu, scale(withoutNyu)), after = winners(five, scale(five));
  console.log(`   ${rule}: adding the NYU map changes the winner among the other four for ${pct(after.filter((id, i) => id !== before[i] && id !== 'NYU').length / DRAWS)} of the weight sets`);
}
