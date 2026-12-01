/* County swap test: change direction error on the three county layouts and see whether the county
 * morph overlap follows. The county version of experiments/swap-test/make_swaps.cjs.
 *
 *   node experiments/county-direction/county_swaps.cjs [--seeds 1,2,3] [--steps 75,150,300,600] [--out FILE]
 *
 * Starts: the three county layouts on main, generator-default from
 * evidence/data/county_generated_default.json and the two Meulemans layouts from
 * evidence/data/county_meulemans_layouts.json. Each start keeps its own cells. One step swaps the
 * cells of two mainland counties whose cells touch; Alaska and Hawaii are never touched. Three arms:
 *
 *   lower   a swap that lowers direction error, drawn from the 5 swaps that lower it most
 *   raise   a swap that raises direction error, drawn from the 5 swaps that raise it most
 *   random  any swap of two touching mainland cells
 *
 * Direction error is dir_mean of evidence/evaluate_layouts.py --group mainland: over the pairs of
 * mainland counties that share a border, the angle in degrees between the direction from one centroid
 * to the other and the direction from one cell to the other, averaged over the pairs. Also recorded:
 * reversed pairs (direction error over 90 degrees, dir_over_90), pairs whose cells still touch
 * (pairs_kept) and mean movement (centroid to cell, in hex steps of the layout's own grid).
 *
 * A run that has no allowed swap left before the last checkpoint also keeps the layout where it stopped.
 *
 * Writes every start and the layouts at each checkpoint into one hex-layout-lab-v2 file that
 * evidence/build_county_morph_data.py and evidence/evaluate_layouts.py read, and a manifest CSV.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');

const ROOT = path.resolve(__dirname, '..', '..');
const Engine = require(path.join(ROOT, 'hex-layouts', 'engine.js'));
const {values} = parseArgs({options: {
  seeds: {type: 'string', default: '1,2,3'},
  steps: {type: 'string', default: '75,150,300,600'},
  out: {type: 'string', default: path.join(__dirname, 'county_swaps.json')}
}});
const ARMS = ['lower', 'raise', 'random'];
const TOP = 5, REVERSED = 90;
const seeds = values.seeds.split(',').map(Number);
const steps = values.steps.split(',').map(Number).sort((a, b) => a - b);
const SQRT3 = Math.sqrt(3);
const BASIS = {'flat-side': [[1, 0], [0.5, SQRT3 / 2]], 'flat-base': [[SQRT3 / 2, 0.5], [0, 1]]};   // as in evaluate_layouts.py
const LAYOUT_FILES = ['county_generated_default.json', 'county_meulemans_layouts.json'].map(f => path.join(ROOT, 'evidence', 'data', f));
const LABEL = {'generator-default': 'generator', 'meulemans-states-p5-d5-s1': 'state walls', 'meulemans-nostates-p5-d5-s1': 'no walls'};

const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'evidence', 'data', 'county_regions.json'), 'utf8'));
const mainland = data.groups.find(g => g.id === 'mainland').regions.map(r => String(r.id));
const byId = new Map(data.regions.map(r => [String(r.id), r]));
const index = new Map(mainland.map((id, i) => [id, i]));          // mainland counties only
const centers = mainland.map(id => byId.get(id).center), n = mainland.length;
// Pairs of mainland counties that share a border, each once, with the direction on the map.
const pairs = [], pairsOf = mainland.map(() => []), mapAngle = [];
mainland.forEach((id, a) => {
  for (const other of byId.get(id).neighbors || []) {
    const b = index.get(String(other));
    if (b === undefined || b <= a) continue;
    pairsOf[a].push(pairs.length); pairsOf[b].push(pairs.length); pairs.push([a, b]);
    mapAngle.push(Math.atan2(centers[b][1] - centers[a][1], centers[b][0] - centers[a][0]));
  }
});

// Small seeded generator (mulberry32), so every run draws the same swaps.
function random(seed) {
  let t = seed >>> 0;
  return () => {
    t = (t + 0x6D2B79F5) >>> 0;
    let x = Math.imul(t ^ (t >>> 15), 1 | t);
    x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
    return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
  };
}

// The mainland part of one layout: cells[k] is a cell, cellOf[i] the cell of mainland county i.
class Layout {
  constructor(candidate) {
    const {origin, step, shape} = candidate.grid, [u, v] = BASIS[shape];
    this.step = step;
    this.cells = []; this.cellOf = new Array(n);
    for (const c of candidate.cells) {
      const i = index.get(String(c.id));
      if (i === undefined) continue;
      this.cellOf[i] = this.cells.length;
      this.cells.push({q: c.q, r: c.r, x: origin[0] + step * (c.q * u[0] + c.r * v[0]), y: origin[1] + step * (c.q * u[1] + c.r * v[1])});
    }
    if (this.cells.length !== n) throw new Error(`${candidate.id}: ${this.cells.length} of ${n} mainland counties have a cell.`);
    this.districtIn = new Array(n);
    this.cellOf.forEach((k, i) => { this.districtIn[k] = i; });
    // Touching pairs of mainland cells never change, because the cells never move.
    this.at = new Map(this.cells.map((c, k) => [`${c.q},${c.r}`, k]));
    this.touching = [];
    this.cells.forEach((c, k) => {
      for (const [dq, dr] of Engine.directions) {
        const other = this.at.get(`${c.q + dq},${c.r + dr}`);
        if (other !== undefined && other > k) this.touching.push([k, other]);
      }
    });
    this.pairError = pairs.map((_, p) => this.error(p));
    this.errorSum = this.pairError.reduce((s, e) => s + e, 0);
    this.reversed = this.pairError.filter(e => e > REVERSED).length;
    this.moveSum = centers.reduce((s, _, i) => s + this.move(i, this.cellOf[i]), 0);
  }
  error(p, swapA = -1, swapB = -1) {
    const [a, b] = pairs[p];
    const cell = i => this.cells[i === swapA ? this.cellOf[swapB] : i === swapB ? this.cellOf[swapA] : this.cellOf[i]];
    const la = cell(a), lb = cell(b);
    const d = Math.abs(mapAngle[p] - Math.atan2(lb.y - la.y, lb.x - la.x)) % (2 * Math.PI);
    return Math.min(d, 2 * Math.PI - d) * 180 / Math.PI;
  }
  move(i, k) { const c = this.cells[k]; return Math.hypot(c.x - centers[i][0], c.y - centers[i][1]) / this.step; }
  get direction() { return this.errorSum / pairs.length; }
  get movement() { return this.moveSum / n; }
  // Map-neighbour pairs whose cells touch.
  get pairsKept() {
    let kept = 0;
    for (const [a, b] of pairs) {
      const ca = this.cells[this.cellOf[a]], cb = this.cells[this.cellOf[b]];
      if (Engine.directions.some(([dq, dr]) => ca.q + dq === cb.q && ca.r + dr === cb.r)) kept++;
    }
    return kept;
  }
  // Change of mean direction error (degrees) if counties a and b swap cells.
  delta(a, b) {
    let dError = 0;
    for (const p of pairsOf[a]) dError += this.error(p, a, b) - this.pairError[p];
    for (const p of pairsOf[b]) if (pairs[p][0] !== a && pairs[p][1] !== a) dError += this.error(p, a, b) - this.pairError[p];
    return dError / pairs.length;
  }
  swap(a, b) {
    this.moveSum += this.move(a, this.cellOf[b]) + this.move(b, this.cellOf[a]) - this.move(a, this.cellOf[a]) - this.move(b, this.cellOf[b]);
    const ka = this.cellOf[a], kb = this.cellOf[b];
    this.cellOf[a] = kb; this.cellOf[b] = ka; this.districtIn[ka] = b; this.districtIn[kb] = a;
    for (const p of new Set([...pairsOf[a], ...pairsOf[b]])) {
      const e = this.error(p);
      this.errorSum += e - this.pairError[p];
      this.reversed += (e > REVERSED) - (this.pairError[p] > REVERSED);
      this.pairError[p] = e;
    }
  }
  options() {
    return this.touching.map(([k, l]) => { const a = this.districtIn[k], b = this.districtIn[l]; return {a, b, dDirection: this.delta(a, b)}; });
  }
}

function choose(layout, arm, draw) {
  if (arm === 'random') { const [k, l] = layout.touching[Math.floor(draw() * layout.touching.length)]; return {a: layout.districtIn[k], b: layout.districtIn[l]}; }
  const sign = arm === 'lower' ? -1 : 1;
  const options = layout.options().filter(o => sign * o.dDirection > 1e-12).sort((x, y) => sign * (y.dDirection - x.dDirection));
  return options.length ? options[Math.floor(draw() * Math.min(TOP, options.length))] : null;
}

const candidates = [], manifest = [];
function record(id, source, arm, seed, swaps, layout) {
  // Every county keeps its entry; a mainland county takes the cell it holds now.
  const cells = source.cells.map(c => {
    const i = index.get(String(c.id));
    if (i === undefined) return {id: c.id, q: c.q, r: c.r};
    const cell = layout.cells[layout.cellOf[i]];
    return {id: c.id, q: cell.q, r: cell.r};
  });
  const changed = cells.filter((c, k) => c.q !== source.cells[k].q || c.r !== source.cells[k].r).length;
  candidates.push({id, grid: source.grid, cells, swapTest: {start: source.id, arm, seed, swaps}});
  manifest.push([id, source.id, LABEL[source.id] || '', arm, seed, swaps, layout.direction.toFixed(4), layout.reversed, layout.pairsKept,
    layout.movement.toFixed(5), changed].join(','));
}

const sources = LAYOUT_FILES.flatMap(file => JSON.parse(fs.readFileSync(file, 'utf8')).candidates);
for (const source of sources) {
  const first = new Layout(source);
  record(`${source.id}-start`, source, 'start', 0, 0, first);
  console.log(`${source.id}: direction error ${first.direction.toFixed(4)} deg over ${pairs.length} pairs, ${first.reversed} reversed, ${first.pairsKept} pairs kept, ${first.touching.length} touching cell pairs`);
  for (const arm of ARMS) for (const seed of seeds) {
    const layout = new Layout(source), draw = random(seed * 1000 + ARMS.indexOf(arm));
    let done = 0;
    for (let s = 1; s <= steps.at(-1); s++) {
      const pick = choose(layout, arm, draw);
      if (!pick) {
        // No swap changes direction error the wanted way any more: keep the layout where the run stopped.
        console.log(`  ${arm.padEnd(6)} seed ${seed}: no allowed swap after ${s - 1} swaps`);
        if (s > 1 && !steps.includes(s - 1)) record(`${source.id}-${arm}-s${seed}-k${s - 1}`, source, arm, seed, s - 1, layout);
        break;
      }
      layout.swap(pick.a, pick.b); done = s;
      if (steps.includes(s)) record(`${source.id}-${arm}-s${seed}-k${s}`, source, arm, seed, s, layout);
    }
    console.log(`  ${arm.padEnd(6)} seed ${seed}: after ${done} swaps direction error ${layout.direction.toFixed(2)}, ${layout.reversed} reversed, ${layout.pairsKept} kept`);
  }
}

fs.writeFileSync(values.out, JSON.stringify({format: 'hex-layout-lab-v2', mode: 'generated',
  source: {regions: 'evidence/data/county_regions.json', sourceSha256: data.metadata.sourceSha256}, candidates}) + '\n');
const manifestPath = values.out.replace(/\.json$/, '') + '_manifest.csv';
fs.writeFileSync(manifestPath, ['id,start,start_label,arm,seed,swaps,direction_error,reversed_pairs,pairs_kept,movement,changed_counties', ...manifest].join('\n') + '\n');
console.log(`${candidates.length} layouts\nwrote ${path.relative(ROOT, values.out)} and ${path.relative(ROOT, manifestPath)}`);
