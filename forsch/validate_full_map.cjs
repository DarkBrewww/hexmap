"use strict";

// Structural and endpoint checks for the generated browser payload.  This
// checks the stored keyframes and the final screen-space endpoint after the
// grid slide. It does not prove intermediate-frame validity or check the
// browser's area normalization, overlap, or the raw-to-schematic intro.
// Usage: node forsch/validate_full_map.cjs [--input=path/to/candidate.js]
//
// County mode (reads the county regions file and a window.COUNTY_FORSCH_DATA
// payload, writes nothing, prints a JSON summary, exits 1 on any failure):
//   node forsch/validate_full_map.cjs --input=<county payload.js>
//     --regions=evidence/data/county_regions.json --hex-radius=4.957310029982905 [--partial]
// It builds each county's flat-side target hex itself (independent of the
// builder). Without --partial every county must have been attempted; with it,
// fewer may be. Failed counties (no keyframes) are allowed in both cases, but
// each attempted id must be in exactly one of districts and failures.

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "..");
const args = process.argv.slice(2);
const USAGE = "Usage: node forsch/validate_full_map.cjs [--input=path/to/candidate.js]\n" +
  "       node forsch/validate_full_map.cjs [--input=county.js] --regions=county_regions.json --hex-radius=<r> [--partial]";
const flags = {};
let badArgs = false;
for (const arg of args) {
  const m = arg.match(/^--(input|regions|hex-radius)=(.+)$/);
  if (m && !(m[1] in flags)) flags[m[1]] = m[2];
  else if (arg === "--partial" && !flags.partial) flags.partial = true;
  else badArgs = true;
}
const COUNTY = flags.regions !== undefined;
if (badArgs || (!COUNTY && (flags["hex-radius"] !== undefined || flags.partial)) ||
    (COUNTY && !(Number.isFinite(+flags["hex-radius"]) && +flags["hex-radius"] > 0))) {
  console.error(USAGE);
  process.exit(1);
}
const INPUT = flags.input ? path.resolve(flags.input)
  : COUNTY ? path.join(ROOT, "evidence", "data", "county_forsch_data.js") : path.join(ROOT, "forsch_map_data.js");

function readDistricts() {
  const html = fs.readFileSync(path.join(ROOT, "district_morph.html"), "utf8");
  const marker = 'id="data">';
  const start = html.indexOf(marker);
  const end = html.indexOf("</script>", start);
  if (start < 0 || end < 0) throw new Error("district_morph.html has no embedded data");
  return JSON.parse(html.slice(start + marker.length, end));
}

function readGenerated() {
  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(INPUT, "utf8"), context, { timeout: 5000 });
  return context.window.FORSCH_MAP_DATA;
}

function area(ring) {
  let sum = 0;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i], q = ring[(i + 1) % ring.length];
    sum += p[0] * q[1] - q[0] * p[1];
  }
  return sum / 2;
}

function pointSegmentDistance(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], length2 = dx * dx + dy * dy;
  const t = length2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}

function boundaryDistance(p, ring) {
  let best = Infinity;
  for (let i = 0; i < ring.length; i++) best = Math.min(best, pointSegmentDistance(p, ring[i], ring[(i + 1) % ring.length]));
  return best;
}

function flatRing(flat, transform = (x, y) => [x, y]) {
  const ring = [];
  for (let i = 0; i < flat.length; i += 2) ring.push(transform(flat[i], flat[i + 1]));
  return ring;
}

// County hex corners, written independently of the builder: pointy sides
// left and right ("flat-side"), corner k at angle (2k - 1) * 30 degrees, y down.
function countyHex(center, radius) {
  return Array.from({ length: 6 }, (_, k) => {
    const angle = (2 * k - 1) * Math.PI / 6;
    return [center[0] + radius * Math.cos(angle), center[1] - radius * Math.sin(angle)];
  });
}

function validateCounties() {
  const crypto = require("crypto");
  const regionsFile = path.resolve(flags.regions), radius = +flags["hex-radius"], partial = !!flags.partial;
  const regionsBytes = fs.readFileSync(regionsFile);
  const regions = JSON.parse(regionsBytes.toString("utf8")).regions;
  const byId = new Map(regions.map((region) => [region.id, region]));
  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(INPUT, "utf8"), context, { timeout: 20000 });
  const generated = context.window.COUNTY_FORSCH_DATA;
  if (!generated || !generated.districts || typeof generated.districts !== "object" || !generated.coverage || typeof generated.coverage.failures !== "object") {
    throw new Error("Input has no COUNTY_FORSCH_DATA.districts and coverage.failures objects");
  }
  const failures = [];
  const fail = (id, message) => failures.push(`${id} ${byId.has(id) ? byId.get(id).name : "?"}: ${message}`);
  const coverage = generated.coverage, done = Object.keys(generated.districts), failed = Object.keys(coverage.failures);

  // Meta and coverage.
  const meta = generated.meta || {}, metaInput = meta.input || {};
  if (metaInput.hexRadius !== radius) failures.push(`meta.input.hexRadius ${metaInput.hexRadius} is not --hex-radius ${radius}`);
  const regionsHash = crypto.createHash("sha256").update(regionsBytes).digest("hex");
  if (metaInput.sha256 !== regionsHash) failures.push(`meta.input.sha256 does not match ${regionsFile}`);
  if (coverage.total !== regions.length) failures.push(`coverage.total ${coverage.total} is not ${regions.length}`);
  if (!Number.isInteger(coverage.attempted) || coverage.attempted < 0 || coverage.attempted > regions.length) failures.push(`coverage.attempted ${coverage.attempted} is out of range`);
  if (!partial && coverage.attempted !== regions.length) failures.push(`coverage is not complete: attempted ${coverage.attempted} of ${regions.length} (use --partial for a limited run)`);
  if (coverage.succeeded !== done.length) failures.push(`coverage.succeeded ${coverage.succeeded} is not ${done.length} keyframe entries`);
  if (coverage.failed !== failed.length) failures.push(`coverage.failed ${coverage.failed} is not ${failed.length} failure entries`);
  if (done.length + failed.length !== coverage.attempted) failures.push(`succeeded + failed = ${done.length + failed.length}, attempted = ${coverage.attempted}`);
  const typeCounts = {};
  for (const id of failed) {
    const entry = coverage.failures[id];
    if (!byId.has(id)) { fail(id, "failure id is not a county"); continue; }
    if (generated.districts[id]) fail(id, "listed both as succeeded and as failed");
    if (!entry || typeof entry.type !== "string" || entry.name !== byId.get(id).name || !Number.isInteger(entry.attempts)) fail(id, `bad failure entry ${JSON.stringify(entry)}`);
    else typeCounts[entry.type] = (typeCounts[entry.type] || 0) + 1;
    if (!byId.get(id).rings.length && entry && entry.type !== "no rings") fail(id, "ring-less county not typed \"no rings\"");
  }
  const byType = coverage.failuresByType || {};
  if (JSON.stringify(Object.keys(byType).sort().map((k) => [k, byType[k]])) !== JSON.stringify(Object.keys(typeCounts).sort().map((k) => [k, typeCounts[k]]))) {
    failures.push(`failuresByType ${JSON.stringify(byType)} does not match the failure entries ${JSON.stringify(typeCounts)}`);
  }
  if (!partial) for (const region of regions) if (!generated.districts[region.id] && !coverage.failures[region.id]) fail(region.id, "not attempted");

  // Endpoint checks for every succeeded county.
  let maxGeneratedToHex = 0, maxHexToGenerated = 0, maxRelativeAreaError = 0;
  for (const id of done.slice().sort()) {
    const region = byId.get(id), morph = generated.districts[id];
    if (!region) { fail(id, "keyframe id is not a county"); continue; }
    if (!region.rings.length) fail(id, "ring-less county has keyframes");
    if (!Array.isArray(morph.keyTimes) || !Array.isArray(morph.states) || morph.states.length < 2 ||
        morph.keyTimes.some((value) => !Number.isFinite(value)) ||
        !Number.isInteger(morph.statePoints) || morph.statePoints < 3 ||
        !Array.isArray(morph.slide) || morph.slide.length !== 2 || morph.slide.some((value) => !Number.isFinite(value)) ||
        morph.states.some((state) => !Array.isArray(state) || state.length !== morph.statePoints * 2 || state.some((value) => !Number.isFinite(value)))) {
      fail(id, "invalid keyTimes, states, statePoints, or slide");
      continue;
    }
    if (morph.keyTimes.length !== morph.states.length) fail(id, "keyframe count mismatch");
    if (morph.keyTimes[0] !== 0 || morph.keyTimes.at(-1) !== 1) fail(id, "keyTimes do not span [0,1]");
    for (let i = 1; i < morph.keyTimes.length; i++) if (!(morph.keyTimes[i] > morph.keyTimes[i - 1])) { fail(id, "keyTimes are not strictly increasing"); break; }
    if (!(morph.sourceScale > 0) || !Number.isFinite(morph.sourceScale)) fail(id, "invalid sourceScale");
    const finalRing = flatRing(morph.states.at(-1), (x, y) => [x + morph.slide[0], y + morph.slide[1]]);
    const hex = countyHex(region.center, radius);
    const toHex = Math.max(...finalRing.map((point) => boundaryDistance(point, hex)));
    const fromHex = Math.max(...hex.map((point) => boundaryDistance(point, finalRing)));
    const relativeAreaError = Math.abs(Math.abs(area(finalRing)) - Math.abs(area(hex))) / Math.abs(area(hex));
    maxGeneratedToHex = Math.max(maxGeneratedToHex, toHex);
    maxHexToGenerated = Math.max(maxHexToGenerated, fromHex);
    maxRelativeAreaError = Math.max(maxRelativeAreaError, relativeAreaError);
    if (toHex > 0.01 || fromHex > 0.01 || relativeAreaError > 0.001) {
      fail(id, `final endpoint differs from hex (distances ${toHex.toFixed(4)}/${fromHex.toFixed(4)}, area error ${relativeAreaError.toExponential(2)})`);
    }
  }

  console.log(JSON.stringify({
    input: INPUT,
    regions: regions.length,
    hexRadius: radius,
    partial,
    generated: done.length,
    coverage: { total: coverage.total, attempted: coverage.attempted, succeeded: coverage.succeeded, failed: coverage.failed, failuresByType: coverage.failuresByType },
    maxGeneratedToHex,
    maxHexToGenerated,
    maxRelativeAreaError,
    failures: failures.length,
  }, null, 2));
  if (failures.length) {
    for (const failure of failures.slice(0, 30)) console.error(failure);
    process.exitCode = 1;
  }
}

// County mode stops here; the district checks below are unchanged.
if (COUNTY) {
  validateCounties();
  return;
}

const source = readDistricts();
const generated = readGenerated();
if (!generated || !generated.districts || typeof generated.districts !== "object") {
  throw new Error("Input has no FORSCH_MAP_DATA.districts object");
}
const failures = [];
let maxGeneratedToHex = 0, maxHexToGenerated = 0, maxRelativeAreaError = 0;

if (!generated.coverage || generated.coverage.total !== source.length || generated.coverage.attempted !== source.length || generated.coverage.succeeded !== source.length || generated.coverage.failed !== 0 || Object.keys(generated.districts).length !== source.length) {
  failures.push(`coverage is not complete: ${JSON.stringify(generated && generated.coverage)}`);
}

for (const district of source) {
  const morph = generated.districts[district.f];
  const fail = (message) => failures.push(`${district.f} ${district.n}: ${message}`);
  if (!morph) { fail("missing generated morph"); continue; }
  if (!Array.isArray(morph.keyTimes) || !Array.isArray(morph.states) || morph.states.length < 2 ||
      morph.keyTimes.some((value) => !Number.isFinite(value)) ||
      !Number.isInteger(morph.statePoints) || morph.statePoints < 3 ||
      !Array.isArray(morph.slide) || morph.slide.length !== 2 || morph.slide.some((value) => !Number.isFinite(value)) ||
      morph.states.some((state) => !Array.isArray(state) || state.length !== morph.statePoints * 2 || state.some((value) => !Number.isFinite(value)))) {
    fail("invalid keyTimes, states, statePoints, or slide");
    continue;
  }
  if (morph.keyTimes.length !== morph.states.length || morph.states.length < 2) fail("keyframe count mismatch");
  if (morph.keyTimes[0] !== 0 || morph.keyTimes.at(-1) !== 1) fail("keyTimes do not span [0,1]");
  for (let i = 1; i < morph.keyTimes.length; i++) if (!(morph.keyTimes[i] > morph.keyTimes[i - 1])) fail("keyTimes are not strictly increasing");
  const expectedLength = morph.statePoints * 2;
  for (const state of morph.states) {
    if (state.length !== expectedLength) fail("state point count mismatch");
    if (state.some((value) => !Number.isFinite(value))) fail("non-finite coordinate");
  }
  if (!(morph.sourceScale > 0) || !Number.isFinite(morph.sourceScale)) fail("invalid sourceScale");

  const finalRing = flatRing(morph.states.at(-1), (x, y) => [x + morph.slide[0], y + morph.slide[1]]);
  const hex = district.k;
  const toHex = Math.max(...finalRing.map((point) => boundaryDistance(point, hex)));
  const fromHex = Math.max(...hex.map((point) => boundaryDistance(point, finalRing)));
  const relativeAreaError = Math.abs(Math.abs(area(finalRing)) - Math.abs(area(hex))) / Math.abs(area(hex));
  maxGeneratedToHex = Math.max(maxGeneratedToHex, toHex);
  maxHexToGenerated = Math.max(maxHexToGenerated, fromHex);
  maxRelativeAreaError = Math.max(maxRelativeAreaError, relativeAreaError);
  if (toHex > 0.01 || fromHex > 0.01 || relativeAreaError > 0.001) {
    fail(`final endpoint differs from hex (distances ${toHex.toFixed(4)}/${fromHex.toFixed(4)}, area error ${relativeAreaError.toExponential(2)})`);
  }
}

console.log(JSON.stringify({
  input: INPUT,
  districts: source.length,
  generated: Object.keys(generated.districts).length,
  coverage: generated.coverage,
  maxGeneratedToHex,
  maxHexToGenerated,
  maxRelativeAreaError,
  failures: failures.length,
}, null, 2));

if (failures.length) {
  for (const failure of failures.slice(0, 30)) console.error(failure);
  process.exitCode = 1;
}
