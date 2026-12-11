"use strict";
// Tests for the county morph page, run on the page's own geometry code.
//
//   node evidence/county_morph_tests.cjs
//
// Reads county_morph.html, index.html, evidence/data/county_morph_data.js (made by
// python evidence/build_county_morph_data.py) and evidence/data/county_forsch_data.js (made by
// forsch/build_full_map.cjs in county mode, see evidence/README.md). Writes nothing. Node built-ins only.
// (a) The functions county_morph.html copies from index.html (signedArea, matchRingToHex,
//     sampleLinearPart, shoelace, orient, segmentsCross, crossesItself, plus the SAMPLES, buffer
//     and EPS lines they use, and for the Forsch hybrid flatArea, reverseFlat, ringSampler,
//     pairRingsByArc, pairRingsAnchored, linearAreaCoefficients, prepareForsch, sampleForschMain,
//     sampleDistrictPart and the FORSCH_INTRO and forschReady lines) are text-identical to index.html's.
// Then the block between "// BEGIN GEOMETRY" and "// END GEOMETRY" runs in node's vm with the
// data, for every layout and both groups (mainland, all), through prepareCounties as the page does:
// (b) the region counts are 3108 and 3142, in the group's id order;
// (c) every sampled coordinate is finite at t = 0, 0.5 and 1;
// (d) at t = 0 the main ring's points lie on the county's largest ring and include every vertex
//     of it, at t = 1 they lie on the hex outline, all within 1e-9; other rings start as stored
//     (in either direction) and end at the hex centre;
// (e) the 3 counties with no rings have area 0 at t = 0 and the hex area at t = 1;
// (f) the Forsch hybrid: forschReady is the number of counties in the group with keyframes; their
//     main ring equals Linear exactly at t = 0 and t = 1, is finite at t = 0.06, 0.12, 0.5 and 0.9,
//     and has the Linear main ring's area there within 1e-6 relative; every other part, and every
//     part of a county without keyframes, equals Linear at every t sampled.
// (g) The neighbour view: for every layout and both groups, countyNeighbours' kept, map-only and
//     hex-only sets are symmetric, kept and map-only split each county's map neighbours, and their
//     totals halved equal pairs_kept, pairs_lost and false_pairs of evaluate_layouts.py in
//     evidence/county_morph/{mainland,fullmap}/layout_metrics.csv.
// Prints PASS per check and per group, and exits 1 on the first failure.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.dirname(__dirname);
const TOL = 1e-9;
const read = (p) => fs.readFileSync(path.join(ROOT, p), "utf8");
const indexHtml = read("index.html");
const pageHtml = read("county_morph.html");
const dataText = read("evidence/data/county_morph_data.js");
const forschText = read("evidence/data/county_forsch_data.js");

// A function at two-space indent runs from "  function name(" to the next line that is "  }".
function extractFunction(text, name) {
  const lines = text.split("\n");
  const start = lines.findIndex((l) => l.startsWith(`  function ${name}(`));
  assert.ok(start >= 0, `function ${name} not found`);
  const end = lines.findIndex((l, i) => i > start && l === "  }");
  assert.ok(end > start, `end of function ${name} not found`);
  return lines.slice(start, end + 1).join("\n");
}
// The same, but ending where the braces opened on the first line close, for functions whose body
// is not indented one step (prepareForsch: its for loop also ends with a line "  }").
function extractFunctionByBraces(text, name) {
  const lines = text.split("\n");
  const start = lines.findIndex((l) => l.startsWith(`  function ${name}(`));
  assert.ok(start >= 0, `function ${name} not found`);
  let depth = 0, opened = false;
  for (let i = start; i < lines.length; i++) {
    for (const ch of lines[i]) {
      if (ch === "{") { depth++; opened = true; } else if (ch === "}") depth--;
    }
    if (opened && depth === 0) return lines.slice(start, i + 1).join("\n");
  }
  assert.fail(`end of function ${name} not found`);
}
function extractLine(text, prefix) {
  const found = text.split("\n").filter((l) => l.startsWith(prefix));
  assert.equal(found.length, 1, `expected one line starting ${JSON.stringify(prefix)}, found ${found.length}`);
  return found[0];
}

// ---------------------------------------------------------------- (a)
const COPIED = ["signedArea", "matchRingToHex", "sampleLinearPart", "shoelace", "orient", "segmentsCross", "crossesItself"];
const HELPER_LINES = ["  const SAMPLES = 60, PHASES = 240;", "  let bufX = new Float64Array(4096), bufY = new Float64Array(4096);", "  const EPS = 1e-7;"];
const begin = pageHtml.indexOf("\n  // BEGIN GEOMETRY\n"), endMark = pageHtml.indexOf("\n  // END GEOMETRY\n");
assert.ok(begin >= 0 && endMark > begin, "GEOMETRY markers not found in county_morph.html");
const block = pageHtml.slice(begin + 1, endMark + 1);
for (const name of COPIED) assert.equal(extractFunction(block, name), extractFunction(indexHtml, name), `${name} differs from index.html`);
assert.equal(extractFunction(block, "ensureBuffers"), extractFunction(indexHtml, "ensureBuffers"), "ensureBuffers differs from index.html");
for (const prefix of HELPER_LINES) assert.equal(extractLine(block, prefix), extractLine(indexHtml, prefix), `${prefix.trim()} differs`);
const FORSCH_COPIED = ["flatArea", "reverseFlat", "ringSampler", "pairRingsByArc", "pairRingsAnchored", "linearAreaCoefficients",
  "prepareForsch", "sampleForschMain", "sampleDistrictPart"];
const FORSCH_LINES = ["  const FORSCH_INTRO = 0.12;", "  let forschReady = 0;"];
for (const name of FORSCH_COPIED) {
  assert.equal(extractFunctionByBraces(block, name), extractFunctionByBraces(indexHtml, name), `${name} differs from index.html`);
}
for (const prefix of FORSCH_LINES) assert.equal(extractLine(block, prefix), extractLine(indexHtml, prefix), `${prefix.trim()} differs`);
assert.ok(!/\b(document|window|d3)\b/.test(block.replace(/^\s*\/\/.*$/gm, "")), "the GEOMETRY block uses the DOM or d3");
console.log(`PASS (a) ${COPIED.length} copied functions, ensureBuffers and ${HELPER_LINES.length} helper lines are identical to index.html, ` +
  `and so are the ${FORSCH_COPIED.length} Forsch functions and ${FORSCH_LINES.length} Forsch lines`);

// ---------------------------------------------------------------- run the block
const context = vm.createContext({ window: {} });
vm.runInContext(dataText, context, { filename: "county_morph_data.js" });
vm.runInContext(forschText, context, { filename: "county_forsch_data.js" });
vm.runInContext(`(function () {
const DATA = window.COUNTY_MORPH_DATA, FORSCH = window.COUNTY_FORSCH_DATA;
${block}
globalThis.geometry = {
  DATA, FORSCH, prepareCounties, groupIds, signedArea, countyNeighbours,
  get forschReady() { return forschReady; },
  sample(part, tt) {
    const m = sampleLinearPart(part, tt);
    return { x: Array.from(bufX.subarray(0, m)), y: Array.from(bufY.subarray(0, m)), area: shoelace(m) };
  },
  sampleMode(d, p, tt, mode) {
    const m = sampleDistrictPart(d, p, tt, mode);
    return { x: Array.from(bufX.subarray(0, m)), y: Array.from(bufY.subarray(0, m)), area: shoelace(m) };
  },
};
})();`, context, { filename: "county_morph.html:geometry", timeout: 120000 });
const G = context.geometry;
const DATA = G.DATA, FORSCH = G.FORSCH;
assert.ok(FORSCH && FORSCH.districts, "evidence/data/county_forsch_data.js has no COUNTY_FORSCH_DATA");

function pointSegmentDistance(x, y, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const den = dx * dx + dy * dy;
  const f = den ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / den)) : 0;
  return Math.hypot(x - a[0] - f * dx, y - a[1] - f * dy);
}
function distanceToRing(x, y, ring) {
  let best = Infinity;
  for (let j = 0; j < ring.length; j++) best = Math.min(best, pointSegmentDistance(x, y, ring[j], ring[(j + 1) % ring.length]));
  return best;
}
// Corners worked out here, not taken from the page: pointy-top for flat-side, flat-top for flat-base.
function expectedCorners([X, Y], R, shape) {
  const out = [];
  for (let k = 0; k < 6; k++) {
    const a = (Math.PI / 180) * ((shape === "flat-base" ? 0 : -30) + 60 * k);
    out.push([X + R * Math.cos(a), Y - R * Math.sin(a)]);
  }
  return out;
}

const regionById = new Map(DATA.regions.map((r) => [r.id, r]));
const ringless = Array.from(DATA.regions.filter((r) => !r.rings.length), (r) => r.id);
assert.deepEqual(ringless, ["51610", "51678", "51685"], "unexpected ring-less counties");
const EXPECTED = { mainland: 3108, all: 3142 };

for (const group of ["mainland", "all"]) {
  let parts = 0, points = 0, worst0 = 0, worst1 = 0, ringlessSeen = 0;
  for (const layout of DATA.layouts) {
    const label = `${group} / ${layout.id}`;
    const ids = G.groupIds(DATA, group);
    const items = G.prepareCounties(DATA, layout, ids, FORSCH);
    // (b)
    assert.equal(items.length, EXPECTED[group], `${label}: ${items.length} counties`);
    assert.deepEqual(Array.from(items, (d) => d.id), Array.from(ids), `${label}: counties out of order`);
    const cells = new Map(layout.cells.map((c) => [c[0], c]));
    for (const d of items) {
      const region = regionById.get(d.id), cell = cells.get(d.id);
      const center = [cell[3], cell[4]];
      assert.deepEqual(Array.from(d.center), center, `${label} ${d.id}: hex centre is not the layout cell`);
      const corners = expectedCorners(center, layout.radius, layout.shape);
      // (c)
      for (const tt of [0, 0.5, 1]) {
        for (const part of d.parts) {
          const s = G.sample(part, tt);
          for (let i = 0; i < s.x.length; i++) {
            assert.ok(Number.isFinite(s.x[i]) && Number.isFinite(s.y[i]), `${label} ${d.id}: non-finite point at t=${tt}`);
          }
          points += s.x.length;
        }
      }
      parts += d.parts.length;
      if (!region.rings.length) {
        // (e)
        assert.equal(d.parts.length, 1, `${label} ${d.id}: ring-less county has ${d.parts.length} parts`);
        const a0 = G.sample(d.parts[0], 0).area, a1 = Math.abs(G.sample(d.parts[0], 1).area);
        const hexArea = (3 * Math.sqrt(3) / 2) * layout.radius * layout.radius;
        assert.equal(a0, 0, `${label} ${d.id}: area ${a0} at t=0`);
        assert.ok(Math.abs(a1 - hexArea) <= TOL, `${label} ${d.id}: area ${a1} at t=1, hex ${hexArea}`);
        ringlessSeen++;
        continue;
      }
      // (d)
      let main = 0;
      region.rings.forEach((r, j) => { if (Math.abs(G.signedArea(r)) > Math.abs(G.signedArea(region.rings[main]))) main = j; });
      const ring = region.rings[main];
      const s0 = G.sample(d.parts[0], 0), s1 = G.sample(d.parts[0], 1);
      for (let i = 0; i < s0.x.length; i++) {
        const e = distanceToRing(s0.x[i], s0.y[i], ring);
        worst0 = Math.max(worst0, e);
        assert.ok(e <= TOL, `${label} ${d.id}: t=0 point ${i} is ${e} from the county outline`);
      }
      for (const [vx, vy] of ring) {
        let e = Infinity;
        for (let i = 0; i < s0.x.length; i++) e = Math.min(e, Math.hypot(s0.x[i] - vx, s0.y[i] - vy));
        assert.ok(e <= TOL, `${label} ${d.id}: outline vertex (${vx}, ${vy}) is missing at t=0 (nearest ${e})`);
      }
      for (let i = 0; i < s1.x.length; i++) {
        const e = distanceToRing(s1.x[i], s1.y[i], corners);
        worst1 = Math.max(worst1, e);
        assert.ok(e <= TOL, `${label} ${d.id}: t=1 point ${i} is ${e} from the hex outline`);
      }
      const others = region.rings.filter((_, j) => j !== main);
      assert.equal(d.parts.length, 1 + others.length, `${label} ${d.id}: ${d.parts.length} parts for ${region.rings.length} rings`);
      others.forEach((r, k) => {
        const a = G.sample(d.parts[k + 1], 0), b = G.sample(d.parts[k + 1], 1);
        const got = a.x.map((x, i) => [x, a.y[i]]);
        const same = JSON.stringify(got) === JSON.stringify(r) || JSON.stringify(got) === JSON.stringify(r.slice().reverse());
        assert.ok(same, `${label} ${d.id}: ring ${k + 1} doesn't start as stored`);
        assert.ok(b.x.every((x, i) => x === center[0] && b.y[i] === center[1]), `${label} ${d.id}: ring ${k + 1} doesn't end at the hex centre`);
      });
    }
  }
  assert.equal(ringlessSeen, 3 * DATA.layouts.length, `${group}: saw ${ringlessSeen} ring-less counties`);
  console.log(`PASS ${group}: ${DATA.layouts.length} layouts x ${EXPECTED[group]} counties (b), ${parts} parts and ${points} sampled points finite at t = 0, 0.5, 1 (c), ` +
    `worst distance to the outline at t=0 ${worst0.toExponential(1)} and to the hex at t=1 ${worst1.toExponential(1)} (d), ring-less counties area 0 then hex area (e)`);
}
// ---------------------------------------------------------------- (f)
const F_TIMES = [0.06, 0.12, 0.5, 0.9];
const AREA_TOL = 1e-6;
const sameSample = (a, b) => a.x.length === b.x.length && a.x.every((v, i) => v === b.x[i] && a.y[i] === b.y[i]);
let fChecked = 0, fFallback = 0, fWorstArea = 0;
for (const group of ["mainland", "all"]) {
  const ids = G.groupIds(DATA, group);
  for (const layout of DATA.layouts) {
    const label = `(f) ${group} / ${layout.id}`;
    const items = G.prepareCounties(DATA, layout, ids, FORSCH);
    const withKeys = ids.filter((id) => FORSCH.districts[id]).length;
    assert.equal(G.forschReady, withKeys, `${label}: forschReady ${G.forschReady}, counties with keyframes ${withKeys}`);
    for (const d of items) {
      if (!d.forsch) {
        for (const tt of [0, ...F_TIMES, 1]) {
          d.parts.forEach((part, p) => {
            assert.ok(sameSample(G.sampleMode(d, p, tt, "forsch"), G.sample(part, tt)), `${label} ${d.id}: no keyframes but part ${p} differs from Linear at t=${tt}`);
          });
        }
        fFallback++;
        continue;
      }
      for (const tt of [0, 1]) {
        assert.ok(sameSample(G.sampleMode(d, 0, tt, "forsch"), G.sample(d.parts[0], tt)), `${label} ${d.id}: main ring differs from Linear at t=${tt}`);
      }
      for (const tt of F_TIMES) {
        const f = G.sampleMode(d, 0, tt, "forsch"), l = G.sample(d.parts[0], tt);
        for (let i = 0; i < f.x.length; i++) {
          assert.ok(Number.isFinite(f.x[i]) && Number.isFinite(f.y[i]), `${label} ${d.id}: non-finite Forsch point at t=${tt}`);
        }
        const rel = Math.abs(Math.abs(f.area) - Math.abs(l.area)) / Math.abs(l.area);
        fWorstArea = Math.max(fWorstArea, rel);
        assert.ok(rel <= AREA_TOL, `${label} ${d.id}: Forsch area ${f.area} vs Linear ${l.area} at t=${tt} (relative ${rel})`);
      }
      for (let p = 1; p < d.parts.length; p++) {
        for (const tt of [0, ...F_TIMES, 1]) {
          assert.ok(sameSample(G.sampleMode(d, p, tt, "forsch"), G.sample(d.parts[p], tt)), `${label} ${d.id}: part ${p} differs from Linear at t=${tt}`);
        }
      }
      fChecked++;
    }
  }
}
console.log(`PASS (f) ${DATA.layouts.length} layouts x 2 groups: ${fChecked} county views with keyframes equal Linear at t = 0 and 1, ` +
  `finite at t = ${F_TIMES.join(", ")}, area within ${AREA_TOL} of Linear (worst ${fWorstArea.toExponential(1)}); ` +
  `${fFallback} county views without keyframes equal Linear at every t sampled`);

// ---------------------------------------------------------------- (g) neighbour view
function readMetrics(dir) {
  const lines = read(`evidence/county_morph/${dir}/layout_metrics.csv`).trim().split(/\r?\n/);
  const head = lines[0].split(",");
  const col = (name) => head.indexOf(name);
  const out = new Map();
  for (const line of lines.slice(1)) {
    const v = line.split(",");
    out.set(v[col("layout")], { kept: Number(v[col("pairs_kept")]), lost: Number(v[col("pairs_lost")]), fresh: Number(v[col("false_pairs")]) });
  }
  return out;
}
const METRICS_DIR = { mainland: "mainland", all: "fullmap" };
for (const group of ["mainland", "all"]) {
  const metrics = readMetrics(METRICS_DIR[group]);
  const ids = G.groupIds(DATA, group);
  const inView = new Set(ids);
  const parts = [];
  for (const layout of DATA.layouts) {
    const nb = G.countyNeighbours(DATA, layout, ids);
    assert.equal(nb.size, ids.length, `${group} ${layout.id}: one entry per county`);
    let kept = 0, lost = 0, fresh = 0;
    for (const id of ids) {
      const n = nb.get(id);
      for (const [kind, set] of Object.entries(n)) {
        for (const other of set) assert.ok(nb.get(other)[kind].has(id), `${group} ${layout.id}: ${kind} ${id}-${other} is not symmetric`);
      }
      const mapN = regionById.get(id).neighbors.filter((x) => inView.has(x));
      assert.equal(n.kept.size + n.lost.size, mapN.length, `${group} ${layout.id} ${id}: kept + map only is not the map neighbours`);
      assert.ok(n.kept.size + n.fresh.size <= 6, `${group} ${layout.id} ${id}: more than 6 touching cells`);
      kept += n.kept.size; lost += n.lost.size; fresh += n.fresh.size;
    }
    const want = metrics.get(layout.id);
    assert.ok(want, `${layout.id} missing from evidence/county_morph/${METRICS_DIR[group]}/layout_metrics.csv`);
    assert.deepEqual({ kept: kept / 2, lost: lost / 2, fresh: fresh / 2 }, want, `${group} ${layout.id}: totals differ from layout_metrics.csv`);
    parts.push(`${layout.id} ${want.kept}/${want.lost}/${want.fresh}`);
  }
  console.log(`PASS (g) ${group}: neighbour sets symmetric and totals (kept/map only/hex only pairs) equal layout_metrics.csv: ${parts.join(", ")}`);
}
console.log("all county morph tests passed");
