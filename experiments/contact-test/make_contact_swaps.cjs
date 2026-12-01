/* Contact test: is losing neighbour contact a cause of morph overlap of its own, apart from direction error?
 *
 *   node experiments/contact-test/make_contact_swaps.cjs [--arms LIST] [--starts ID,ID,ID] [--seeds 1,2,3]
 *        [--steps 10,20,40,80] [--out FILE]
 *
 * Built on experiments/swap-test/make_swaps.cjs: the same three starts on the Fixed NYU grid, the same
 * swaps of two districts whose cells touch, the same seeded draws. A pair of map neighbours is in
 * contact when its two cells touch (pairs_kept of evidence/evaluate_layouts.py counts these pairs).
 *
 *   fewer-contacts   lowers the number of pairs in contact, keeping mean direction error within
 *                    DIRECTION_TOLERANCE of the start; drawn from the 5 allowed swaps that lower the
 *                    count most, ties broken by the smallest distance from the start's direction error
 *   more-contacts    the same, raising the count
 *   raise-direction  raises mean direction error with the number of pairs in contact unchanged by
 *                    every swap; drawn from the 5 allowed swaps that raise it most
 *   lower-direction  the same, lowering mean direction error
 *
 * An arm that runs out of allowed swaps between two checkpoints also keeps the layout where it stopped.
 *
 * Direction error is dir_mean of evidence/evaluate_layouts.py: for every pair of map neighbours, the
 * angle in degrees between the direction from one district centroid to the other and the direction
 * from one cell to the other, averaged over the pairs.
 *
 * The layouts after each number of swaps in --steps, and every start, go into one hex-layout-lab-v2
 * file that the morph viewer imports. A manifest CSV lists each layout's arm, seed, swaps and metrics.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');

const ROOT = path.resolve(__dirname, '..', '..');
const Engine = require(path.join(ROOT, 'hex-layouts', 'engine.js'));
const Jobs = require(path.join(ROOT, 'hex-layouts', 'jobs.js'));
const Importer = require(path.join(ROOT, 'layout-import.js'));

const {values} = parseArgs({options: {
  starts: {type: 'string', default: 'fixed-n0-t1,fixed-n0p2-t0-s3,fixed-n0p4-t0-s4'},
  seeds: {type: 'string', default: '1,2,3'},
  steps: {type: 'string', default: '10,20,40,80'},
  arms: {type: 'string', default: 'fewer-contacts,more-contacts,raise-direction,lower-direction'},
  'direction-tolerance': {type: 'string', default: '0.25'},
  out: {type: 'string', default: path.join(__dirname, 'contacts.json')}
}});
// Every arm keeps its index here, which seeds its random draws, so adding arms changes no earlier run.
const ALL_ARMS = ['fewer-contacts', 'more-contacts', 'raise-direction', 'lower-direction'];
const ARMS = values.arms.split(',').map(s => s.trim());
for (const arm of ARMS) if (!ALL_ARMS.includes(arm)) throw new Error(`Unknown arm ${arm}.`);
const TOP = 5;                  // the aimed arms draw from this many of the best allowed swaps
// fewer-contacts and more-contacts: largest change of mean direction error from the start, in degrees.
const DIRECTION_TOLERANCE = Number(values['direction-tolerance']);
const REVERSED = 90;            // a pair is reversed above this direction error, as dir_over_90 of evaluate_layouts.py
const starts = values.starts.split(',').map(s => s.trim());
const seeds = values.seeds.split(',').map(Number);
const steps = values.steps.split(',').map(Number).sort((a, b) => a - b);
const LABEL = {'fixed-n0-t1': 'good', 'fixed-n0p2-t0-s3': 'medium', 'fixed-n0p4-t0-s4': 'bad'};

const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'hex-layouts', 'data.json'), 'utf8'));
const regions = data.regions, n = regions.length;
const index = new Map(regions.map((r, i) => [String(r.id), i]));
const ids = regions.map(r => String(r.id));
// Map-neighbour pairs, each once, and the pairs that touch each district.
const pairs = [], pairsOf = regions.map(() => []);
regions.forEach((r, a) => {
  for (const id of r.neighbors || []) {
    const b = index.get(String(id));
    if (b === undefined || b <= a) continue;
    pairsOf[a].push(pairs.length); pairsOf[b].push(pairs.length); pairs.push([a, b]);
  }
});

function parseId(id) {
  const m = /^fixed-n([0-9p]+)-t([0-9p]+)(?:-s(\d+))?$/.exec(id);
  if (!m) throw new Error(`Cannot read the parameters of ${id}.`);
  const num = s => Number(s.replace('p', '.'));
  return {mode: 'nyu-fixed', noise: num(m[1]), transform: num(m[2]), seed: m[3] ? Number(m[3]) : 42};
}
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
function angleBetween(ax, ay, bx, by) {
  const d = Math.abs(Math.atan2(ay, ax) - Math.atan2(by, bx)) % (2 * Math.PI);
  return Math.min(d, 2 * Math.PI - d) * 180 / Math.PI;
}

// A layout as a list of cells, cellOf[i] the cell of district i.
class Layout {
  constructor(result) {
    this.cells = result.cells.map(c => ({x: c.x, y: c.y, q: c.q, r: c.r, originalId: c.originalId}));
    this.referenceStep = result.referenceStep;
    this.cellOf = new Array(n);
    result.cells.forEach((c, k) => { this.cellOf[index.get(String(c.id))] = k; });
    // Touching cell pairs never change, because the cells never move.
    const at = new Map(this.cells.map((c, k) => [`${c.q},${c.r}`, k]));
    this.touching = [];
    this.cells.forEach((c, k) => {
      for (const [dq, dr] of Engine.directions) {
        const other = at.get(`${c.q + dq},${c.r + dr}`);
        if (other !== undefined && other > k) this.touching.push([k, other]);
      }
    });
    this.adjacent = new Set(this.touching.flatMap(([k, l]) => [k * this.cells.length + l, l * this.cells.length + k]));
    this.districtIn = new Array(this.cells.length);
    this.cellOf.forEach((k, i) => { this.districtIn[k] = i; });
    this.pairContact = pairs.map((_, p) => this.contact(p));
    this.contacts = this.pairContact.filter(Boolean).length;
    this.pairError = pairs.map((_, p) => this.error(p));
    this.errorSum = this.pairError.reduce((s, e) => s + e, 0);
    this.reversed = this.pairError.filter(e => e > REVERSED).length;
    this.moveSum = regions.reduce((s, _, i) => s + this.move(i, this.cellOf[i]), 0);
  }
  error(p, swapA = -1, swapB = -1) {
    const [a, b] = pairs[p];
    const cell = i => this.cells[i === swapA ? this.cellOf[swapB] : i === swapB ? this.cellOf[swapA] : this.cellOf[i]];
    const ca = regions[a].center, cb = regions[b].center, la = cell(a), lb = cell(b);
    return angleBetween(cb[0] - ca[0], cb[1] - ca[1], lb.x - la.x, lb.y - la.y);
  }
  // Whether the two districts of a map-neighbour pair sit in touching cells.
  contact(p, swapA = -1, swapB = -1) {
    const [a, b] = pairs[p];
    const cell = i => i === swapA ? this.cellOf[swapB] : i === swapB ? this.cellOf[swapA] : this.cellOf[i];
    return this.adjacent.has(cell(a) * this.cells.length + cell(b));
  }
  move(i, k) { const c = this.cells[k]; return Math.hypot(c.x - regions[i].center[0], c.y - regions[i].center[1]) / this.referenceStep; }
  get direction() { return this.errorSum / pairs.length; }
  get movement() { return this.moveSum / n; }
  // Changes if districts a and b swap cells: direction error (degrees, mean over pairs), mean movement, the
  // number of reversed pairs, the number of pairs in contact, and how many pairs gain or lose contact.
  delta(a, b) {
    const touched = new Set([...pairsOf[a], ...pairsOf[b]]);
    let dError = 0, dReversed = 0, dContacts = 0, contactChanges = 0;
    for (const p of touched) {
      const before = this.pairError[p], after = this.error(p, a, b);
      dError += after - before;
      dReversed += (after > REVERSED) - (before > REVERSED);
      const change = this.contact(p, a, b) - this.pairContact[p];
      dContacts += change; contactChanges += Math.abs(change);
    }
    const dMove = this.move(a, this.cellOf[b]) + this.move(b, this.cellOf[a]) - this.move(a, this.cellOf[a]) - this.move(b, this.cellOf[b]);
    return {dDirection: dError / pairs.length, dMovement: dMove / n, dReversed, dContacts, contactChanges};
  }
  swap(a, b) {
    const touched = new Set([...pairsOf[a], ...pairsOf[b]]);
    this.moveSum += this.delta(a, b).dMovement * n;
    const ka = this.cellOf[a], kb = this.cellOf[b];
    this.cellOf[a] = kb; this.cellOf[b] = ka; this.districtIn[ka] = b; this.districtIn[kb] = a;
    for (const p of touched) {
      const e = this.error(p);
      this.errorSum += e - this.pairError[p];
      this.reversed += (e > REVERSED) - (this.pairError[p] > REVERSED);
      this.pairError[p] = e;
      const c = this.contact(p);
      this.contacts += c - this.pairContact[p];
      this.pairContact[p] = c;
    }
  }
  // Every possible swap now: districts in touching cells, with their changes.
  options() {
    return this.touching.map(([k, l]) => {
      const a = this.districtIn[k], b = this.districtIn[l];
      return {a, b, ...this.delta(a, b)};
    });
  }
  toCells() {
    return regions.map((r, i) => { const c = this.cells[this.cellOf[i]]; return {id: String(r.id), x: c.x, y: c.y, q: c.q, r: c.r, originalId: c.originalId, targetId: String(c.originalId)}; });
  }
}

function choose(layout, arm, draw, startDirection) {
  let options = layout.options();
  if (arm === 'fewer-contacts' || arm === 'more-contacts') {
    const sign = arm === 'fewer-contacts' ? -1 : 1;
    const off = o => Math.abs(layout.direction + o.dDirection - startDirection);
    options = options.filter(o => sign * o.dContacts > 0 && off(o) <= DIRECTION_TOLERANCE)
      .sort((x, y) => sign * (y.dContacts - x.dContacts) || off(x) - off(y));
  } else {
    const sign = arm === 'lower-direction' ? -1 : 1;
    options = options.filter(o => o.dContacts === 0 && sign * o.dDirection > 1e-12).sort((x, y) => sign * (y.dDirection - x.dDirection));
  }
  return options.length ? options[Math.floor(draw() * Math.min(TOP, options.length))] : null;
}

const candidates = [], manifest = [];
function record(id, start, arm, seed, swaps, layout, base, swapped) {
  const cells = layout.toCells();
  const evaluation = Engine.evaluate({regions}, cells, base.transformedCenters, base.step, base.referenceStep);
  Engine.validate({regions}, cells, base.grid);   // throws if two districts share a cell or a cell is off the grid
  const changed = cells.filter((c, i) => c.x !== base.cells[i].x || c.y !== base.cells[i].y).length;
  candidates.push({
    rank: candidates.length + 1, id, mode: 'nyu-fixed', parameters: base.parameters, metrics: evaluation.metrics,
    cells, grid: base.grid, step: base.step, radius: base.radius, referenceStep: base.referenceStep,
    diagnostics: {...evaluation.diagnostics, contactTest: {start, arm, seed, swaps, directionError: layout.direction, pairsInContact: layout.contacts, reversedPairs: layout.reversed, movement: layout.movement, swapped}}
  });
  manifest.push([id, start, LABEL[start] || '', arm, seed, swaps, layout.direction.toFixed(4), layout.contacts, layout.reversed, layout.movement.toFixed(5),
    evaluation.metrics.angle.toFixed(5), evaluation.metrics.adjacency.toFixed(5), changed].join(','));
}

for (const start of starts) {
  const base = Jobs.runOne(data, parseId(start));
  // The start's own cells, in region order, so changed districts can be counted.
  const order = new Map(base.cells.map(c => [String(c.id), c]));
  base.cells = regions.map(r => order.get(String(r.id)));
  const first = new Layout(base);
  record(`${start}-start`, start, 'start', 0, 0, first, base, []);
  console.log(`${start}: direction error ${first.direction.toFixed(2)} deg, ${first.contacts} pairs in contact, ${first.reversed} reversed pairs, movement ${first.movement.toFixed(4)}`);
  for (const arm of ARMS) for (const seed of seeds) {
    const layout = new Layout(base), draw = random(seed * 1000 + ALL_ARMS.indexOf(arm)), swapped = [];
    for (let s = 1; s <= steps.at(-1); s++) {
      const pick = choose(layout, arm, draw, first.direction);
      // An arm can run out of allowed swaps, for example when no swap adds a contact without moving direction error too far.
      if (!pick) {
        console.log(`  ${arm.padEnd(15)} seed ${seed}: no allowed swap after ${s - 1} swaps`);
        // Also keep the layout where the run stopped, so its whole change is scored.
        if (s > 1 && !steps.includes(s - 1)) record(`${start}-${arm}-s${seed}-k${s - 1}`, start, arm, seed, s - 1, layout, base, swapped.slice());
        break;
      }
      layout.swap(pick.a, pick.b);
      swapped.push([ids[pick.a], ids[pick.b]]);
      if (steps.includes(s)) record(`${start}-${arm}-s${seed}-k${s}`, start, arm, seed, s, layout, base, swapped.slice());
    }
    console.log(`  ${arm.padEnd(15)} seed ${seed}: after ${swapped.length} swaps direction error ${layout.direction.toFixed(2)}, ${layout.contacts} in contact, ${layout.reversed} reversed, movement ${layout.movement.toFixed(4)}`);
  }
}

const payload = {
  format: 'hex-layout-lab-v2', mode: 'nyu-fixed', algorithm: Engine.version, exportedAt: new Date().toISOString(),
  source: data.metadata, exportScope: 'all', exportedCount: candidates.length, completed: candidates.length,
  total: candidates.length, incomplete: false, failures: [], nyuTarget: data.nyuTarget, candidates
};
const imported = Importer.parse(payload, ids);
if (imported.length !== candidates.length) throw new Error('The importer did not accept every layout.');
fs.writeFileSync(values.out, JSON.stringify(payload));
const manifestPath = values.out.replace(/\.json$/, '') + '_manifest.csv';
fs.writeFileSync(manifestPath, ['id,start,start_label,arm,seed,swaps,direction_error,pairs_in_contact,reversed_pairs,movement,orientation,adjacency,changed_districts', ...manifest].join('\n') + '\n');
console.log(`${candidates.length} layouts\nwrote ${path.relative(ROOT, values.out)} and ${path.relative(ROOT, manifestPath)}`);
