/* Grid test: does the grid itself change the morph overlap, apart from which district is in which cell?
 *
 *   node experiments/grid-test/make_grid_layouts.cjs [--out FILE]
 *
 * Part A, the same assignment on a changed grid. Two starts: the generator at its defaults on its own
 * grid (gen-default) and Noise 0, Transform 1 on the NYU cells (nyu-n0-t1). Every district keeps its
 * cell; only the grid changes:
 *
 *   same         nothing changes (for the NYU start: the same cells, written as a generated layout)
 *   shift-x2     the whole grid moves two hex steps to the right
 *   shift-y2     the whole grid moves two hex steps down
 *   scale-0p8    the whole grid shrinks to 0.8 of its size around its centre, hexagons included
 *   scale-1p25   the whole grid grows to 1.25 of its size
 *   radius-R     the hexagons are drawn at R of their full size, with the spacing unchanged
 *
 * None of these changes the direction between any two cells, so direction error and the pairs in
 * contact stay as they were.
 *
 * Part B, the generator's grid settings. Noise 0, so nothing is random, with every combination of
 * Shape (flat-side, flat-base), Shift (none, x, y, xy), Smooth (10, 20, 40) and Transform (0, 0.5, 1).
 * Each is one call of Jobs.runOne of hex-layouts/jobs.js: a grid and the assignment the generator
 * finds on it.
 *
 * All layouts go into one hex-layout-lab-v2 file that the morph viewer imports, and a manifest CSV.
 * Direction error and pairs in contact are computed as in evidence/evaluate_layouts.py (dir_mean,
 * pairs_kept).
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');

const ROOT = path.resolve(__dirname, '..', '..');
const Engine = require(path.join(ROOT, 'hex-layouts', 'engine.js'));
const Jobs = require(path.join(ROOT, 'hex-layouts', 'jobs.js'));
const Importer = require(path.join(ROOT, 'layout-import.js'));
const {values} = parseArgs({options: {out: {type: 'string', default: path.join(__dirname, 'grids.json')}}});

const SQRT3 = Math.sqrt(3);
const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'hex-layouts', 'data.json'), 'utf8'));
const regions = data.regions, ids = regions.map(r => String(r.id));
const index = new Map(ids.map((id, i) => [id, i]));
const pairs = [];
regions.forEach((r, a) => { for (const id of r.neighbors || []) { const b = index.get(String(id)); if (b !== undefined && b > a) pairs.push([a, b]); } });
const basisOf = (shape, step) => shape === 'flat-side' ? [[step, 0], [step / 2, SQRT3 * step / 2]] : [[SQRT3 * step / 2, step / 2], [0, step]];
const token = x => String(x).replace('.', 'p');

// Mean direction error in degrees over the map-neighbour pairs, and the number of pairs whose cells touch.
function measure(cells) {
  const cell = new Array(regions.length);
  for (const c of cells) cell[index.get(String(c.id))] = c;
  const at = new Set(cells.map(c => `${c.q},${c.r}`)), key = new Map(cells.map(c => [String(c.id), `${c.q},${c.r}`]));
  let error = 0, contacts = 0;
  for (const [a, b] of pairs) {
    const ca = regions[a].center, cb = regions[b].center, la = cell[a], lb = cell[b];
    const d = Math.abs(Math.atan2(cb[1] - ca[1], cb[0] - ca[0]) - Math.atan2(lb.y - la.y, lb.x - la.x)) % (2 * Math.PI);
    error += Math.min(d, 2 * Math.PI - d) * 180 / Math.PI;
    if (Engine.directions.some(([dq, dr]) => la.q + dq === lb.q && la.r + dr === lb.r)) contacts++;
  }
  if (at.size !== cells.length || key.size !== regions.length) throw new Error('Two districts share a cell.');
  return {direction: error / pairs.length, contacts};
}

// A layout as the fields the viewer needs. Cells are listed in region order.
function layout(result) {
  const byId = new Map(result.cells.map(c => [String(c.id), c]));
  return {shape: result.grid.shape, step: result.step, radius: result.radius, origin: result.grid.origin.slice(), referenceStep: result.referenceStep,
    cells: ids.map(id => { const c = byId.get(id); return {id, x: c.x, y: c.y, q: c.q, r: c.r}; })};
}
const centre = l => [l.cells.reduce((s, c) => s + c.x, 0) / l.cells.length, l.cells.reduce((s, c) => s + c.y, 0) / l.cells.length];
const copy = l => ({...l, origin: l.origin.slice(), cells: l.cells.map(c => ({...c}))});
function moved(l, map) {           // every cell and the origin through the same map of the plane
  const out = copy(l);
  out.origin = map(l.origin);
  for (const c of out.cells) [c.x, c.y] = map([c.x, c.y]);
  return out;
}
const shifted = (l, dx, dy) => moved(l, p => [p[0] + dx * l.step, p[1] + dy * l.step]);
function scaled(l, f) {
  const c = centre(l), out = moved(l, p => [c[0] + f * (p[0] - c[0]), c[1] + f * (p[1] - c[1])]);
  out.step = l.step * f; out.radius = l.radius * f;
  return out;
}
const drawn = (l, ratio) => ({...copy(l), radius: ratio * l.step / SQRT3});

const candidates = [], manifest = [];
function record(id, part, start, variant, l, parameters) {
  const grid = {origin: l.origin, step: l.step, shape: l.shape, basis: basisOf(l.shape, l.step)};
  Engine.validate({regions}, l.cells, grid);      // throws if a cell is off the grid or two districts share one
  const m = measure(l.cells);
  candidates.push({rank: candidates.length + 1, id, mode: 'generated', parameters: {...parameters, shape: l.shape, mode: 'generated'},
    cells: l.cells, grid, step: l.step, radius: l.radius, referenceStep: l.referenceStep,
    diagnostics: {gridTest: {part, start, variant, directionError: m.direction, pairsInContact: m.contacts}}});
  manifest.push([id, part, start, variant, l.shape, parameters.transform ?? '', parameters.smooth ?? '', parameters.shift ?? '', l.step.toFixed(5),
    (l.radius / (l.step / SQRT3)).toFixed(4), m.direction.toFixed(4), m.contacts].join(','));
  return m;
}

// ---------------------------------------------------------------- Part A
const starts = [
  ['gen-default', {noise: 0, transform: 1, smooth: 20, shift: 'none', shape: 'flat-side', seed: 42}],
  ['nyu-n0-t1', {mode: 'nyu-fixed', noise: 0, transform: 1, seed: 42}]
];
for (const [name, parameters] of starts) {
  const base = layout(Jobs.runOne(data, parameters)), ratio = base.radius / (base.step / SQRT3);
  const shown = {noise: parameters.noise, transform: parameters.transform, seed: parameters.seed};
  const variants = [['same', base], ['shift-x2', shifted(base, 2, 0)], ['shift-y2', shifted(base, 0, 2)],
    ['scale-0p8', scaled(base, 0.8)], ['scale-1p25', scaled(base, 1.25)],
    ...[0.6, 0.8, 1].filter(r => Math.abs(r - ratio) > 1e-6).map(r => [`radius-${token(r)}`, drawn(base, r)])];
  console.log(`${name}: step ${base.step.toFixed(3)}, hexagons drawn at ${ratio.toFixed(3)} of their full size`);
  for (const [variant, l] of variants) {
    const m = record(`${name}-${variant}`, 'A', name, variant, l, shown);
    console.log(`  ${variant.padEnd(11)} direction error ${m.direction.toFixed(2)} deg, ${m.contacts} pairs in contact`);
  }
}

// ---------------------------------------------------------------- Part B
const failures = [];
for (const shape of ['flat-side', 'flat-base']) for (const transform of [0, 0.5, 1]) for (const smooth of [10, 20, 40]) for (const shift of ['none', 'x', 'y', 'xy']) {
  const parameters = {noise: 0, transform, smooth, shift, shape, seed: 42};
  const id = `grid-${shape === 'flat-side' ? 'side' : 'base'}-t${token(transform)}-s${smooth}-${shift}`;
  let result;
  try { result = Jobs.runOne(data, parameters); }
  catch (error) { failures.push(`${id}: ${error.message}`); console.log(`${id}: rejected (${error.message})`); continue; }
  const m = record(id, 'B', '', '', layout(result), parameters);
  console.log(`${id.padEnd(26)} step ${result.step.toFixed(3)}, direction error ${m.direction.toFixed(2)} deg, ${m.contacts} pairs in contact`);
}

const payload = {
  format: 'hex-layout-lab-v2', mode: 'generated', algorithm: Engine.version, exportedAt: new Date().toISOString(),
  source: data.metadata, exportScope: 'all', exportedCount: candidates.length, completed: candidates.length,
  total: candidates.length + failures.length, incomplete: false, failures, candidates
};
if (Importer.parse(payload, ids).length !== candidates.length) throw new Error('The importer did not accept every layout.');
fs.writeFileSync(values.out, JSON.stringify(payload));
const manifestPath = values.out.replace(/\.json$/, '') + '_manifest.csv';
fs.writeFileSync(manifestPath, ['id,part,start,variant,shape,transform,smooth,shift,step,radius_ratio,direction_error,pairs_in_contact', ...manifest].join('\n') + '\n');
console.log(`${candidates.length} layouts, ${failures.length} rejected\nwrote ${path.relative(ROOT, values.out)} and ${path.relative(ROOT, manifestPath)}`);
