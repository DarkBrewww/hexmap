"use strict";

// Report on a county Forsch trial run of forsch/build_full_map.cjs.
//
// Reads: the timing file the builder writes in county mode
// (<work>/timing-<output basename>.json) and the payload it wrote
// (window.COUNTY_FORSCH_DATA). Writes nothing; prints the report to stdout.
//
// Run (from the repository root), for example:
//   node forsch/county_trial_report.cjs --timing=<work>/timing-trial-1.js.json
//     --data=<work>/trial-1.js --total=3142 --jobs=8
//
// The projection uses the counties tagged "systematic" in
// forsch/county_trial_ids.txt (every 50th county in id order):
// full-run time = mean systematic seconds x total / jobs, and file size =
// mean systematic bytes per succeeded county x total x systematic success
// rate. The same time figure over every trial county is printed as a
// pessimistic one, since the awkward picks are slower than usual.

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const args = Object.fromEntries(process.argv.slice(2).map((s) => {
  const m = s.match(/^--([^=]+)=(.+)$/);
  if (!m) { usage(); }
  return [m[1], m[2]];
}));
function usage() {
  console.error("Usage: node forsch/county_trial_report.cjs --timing=<timing.json> --data=<payload.js> --total=3142 --jobs=N");
  process.exit(2);
}
if (!args.timing || !args.data || !(+args.total > 0) || !(+args.jobs > 0)) usage();
const TOTAL = +args.total, JOBS = +args.jobs;

const timing = JSON.parse(fs.readFileSync(path.resolve(args.timing), "utf8"));
const context = { window: {} };
const dataText = fs.readFileSync(path.resolve(args.data), "utf8");
vm.runInNewContext(dataText, context, { timeout: 20000 });
const data = context.window.COUNTY_FORSCH_DATA;
if (!data || !data.districts) throw new Error(`${args.data} has no COUNTY_FORSCH_DATA`);

// Exact sum in a fixed order (Neumaier compensation), so reruns print the same.
function fsum(values) {
  let sum = 0, c = 0;
  for (const v of values) {
    const t = sum + v;
    c += Math.abs(sum) >= Math.abs(v) ? (sum - t) + v : (v - t) + sum;
    sum = t;
  }
  return sum + c;
}
const mean = (xs) => (xs.length ? fsum(xs) / xs.length : NaN);
function median(xs) {
  if (!xs.length) return NaN;
  const s = xs.slice().sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
const sec = (ms) => ms / 1000;
const f1 = (x) => (Number.isFinite(x) ? x.toFixed(1) : "n/a");
const f2 = (x) => (Number.isFinite(x) ? x.toFixed(2) : "n/a");

// Bytes a county adds to the payload: its "id":{...} entry plus a comma.
const bytesOf = (id) => Buffer.byteLength(JSON.stringify(id) + ":" + JSON.stringify(data.districts[id]) + ",");

const rows = timing.counties;
console.log(`Trial report: ${args.timing}`);
console.log(`Data: ${args.data} (${Buffer.byteLength(dataText)} bytes)`);
console.log(`Builder: jobs ${timing.jobs}, retry ${timing.retry}, timeout ${timing.timeoutMs} ms, wall ${f1(sec(timing.wallMs))} s`);
console.log("");
console.log("id     tag          result       attempts javaRuns timeouts seconds");
for (const r of rows) {
  const result = r.ok ? "ok" : r.type;
  console.log(`${r.id.padEnd(6)} ${r.tag.padEnd(12)} ${String(result).padEnd(12)} ${String(r.attempts).padStart(8)} ${String(r.javaRuns).padStart(8)} ${String(r.timedOutRuns).padStart(8)} ${f1(sec(r.ms)).padStart(7)}`);
}
const cached = rows.filter((r) => r.cached).length;
if (cached) console.log(`WARNING: ${cached} counties came from the cache; their seconds are not real run times.`);

console.log("");
const ok = rows.filter((r) => r.ok);
const byType = {};
for (const r of rows) if (!r.ok) byType[r.type] = (byType[r.type] || 0) + 1;
console.log(`Counties: ${rows.length}; ok ${ok.length}; failed ${rows.length - ok.length}`);
for (const type of Object.keys(byType).sort()) console.log(`  failed ${type}: ${byType[type]}`);
console.log(`Counties with one or more timed-out Java runs: ${rows.filter((r) => r.timedOutRuns > 0).length}`);
console.log(`Java runs: ${fsum(rows.map((r) => r.javaRuns))}; timed out: ${fsum(rows.map((r) => r.timedOutRuns))}`);

console.log("");
console.log("Seconds per county      n    mean  median     max");
const line = (label, list) => {
  const s = list.map((r) => sec(r.ms));
  console.log(`${label.padEnd(20)} ${String(list.length).padStart(4)} ${f2(mean(s)).padStart(7)} ${f2(median(s)).padStart(7)} ${f2(s.length ? Math.max(...s) : NaN).padStart(7)}`);
};
line("all", rows);
for (const tag of [...new Set(rows.map((r) => r.tag))].sort()) line(tag || "(no tag)", rows.filter((r) => r.tag === tag));

console.log("");
const sys = rows.filter((r) => r.tag === "systematic");
const sysMean = mean(sys.map((r) => sec(r.ms))), allMean = mean(rows.map((r) => sec(r.ms)));
const projSys = sysMean * TOTAL / JOBS, projAll = allMean * TOTAL / JOBS;
console.log(`Projected full run (${TOTAL} counties, ${JOBS} jobs):`);
console.log(`  systematic mean ${f2(sysMean)} s x ${TOTAL} / ${JOBS} = ${f1(projSys)} s = ${f1(projSys / 60)} min`);
console.log(`  all-trial mean  ${f2(allMean)} s x ${TOTAL} / ${JOBS} = ${f1(projAll)} s = ${f1(projAll / 60)} min (pessimistic)`);

console.log("");
const okBytes = ok.map((r) => bytesOf(r.id));
const sysOk = sys.filter((r) => r.ok), sysBytes = sysOk.map((r) => bytesOf(r.id));
const sysRate = sys.length ? sysOk.length / sys.length : NaN;
const sysMeanBytes = mean(sysBytes);
const projBytes = sysMeanBytes * TOTAL * sysRate;
console.log(`Bytes per succeeded county: all ${f1(mean(okBytes))} (n ${okBytes.length}), systematic ${f1(sysMeanBytes)} (n ${sysBytes.length}), max ${okBytes.length ? Math.max(...okBytes) : "n/a"}`);
console.log(`Systematic success rate: ${sysOk.length}/${sys.length} = ${f2(sysRate * 100)}%`);
console.log(`Projected file size: ${f1(sysMeanBytes)} x ${TOTAL} x ${sysRate.toFixed(4)} = ${Math.round(projBytes)} bytes = ${f2(projBytes / 1e6)} MB (${f2(projBytes / 1024 / 1024)} MiB)`);
