// County morph scores for every county layout, read from county_morph.html itself.
//
//   npm install
//   npx playwright install chromium     (once)
//   node evidence/county_morph_scores.cjs [--group mainland|all] [OUT.csv]
//   (defaults: --group mainland, and evidence/county_morph/mainland/morph_scores.csv, or
//   evidence/county_morph/fullmap/morph_scores.csv for --group all)
//
// Reads county_morph.html, evidence/data/county_morph_data.js (python
// evidence/build_county_morph_data.py) and evidence/data/county_forsch_data.js
// (forsch/build_full_map.cjs in county mode). Opens the page in headless Chromium and, for every
// layout baked into the data, calls window.countyMorph.setView(group, layout) in Linear mode and
// copies window.countyMorph.scoresByMode.linear, then calls setMode("forsch") and copies
// scoresByMode.forsch: the page's own 101 frames of each method. Writes one row per layout,
// method and frame with the header of evidence/morph_scores.csv (linear then forsch for each
// layout, layout = the candidate id), which evaluate_layouts.py --morph reads. Fails if the
// page's Forsch button is disabled (no county_forsch_data.js).
// Prints frames and overlap peak per layout and method; the mean render time per frame (101 calls
// to render(t), overlays off) goes to stderr and isn't stored, since it depends on the machine.
//
// The page loads d3 7.9.0 from cdnjs; like evidence/morph_scores.cjs, this serves the same version
// from node_modules, so it runs offline. HEXMAP_CHROMIUM, if set, is the Chromium executable to
// use instead of Playwright's own.
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

const ROOT = path.dirname(__dirname);
const D3 = path.join(ROOT, "node_modules", "d3", "dist", "d3.min.js");
const WAIT = { timeout: 30 * 60 * 1000 };

const args = process.argv.slice(2);
let group = "mainland", outArg = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--group") group = args[++i];
  else if (args[i].startsWith("--group=")) group = args[i].slice(8);
  else if (!outArg) outArg = args[i];
  else throw new Error("usage: node evidence/county_morph_scores.cjs [--group mainland|all] [OUT.csv]");
}
if (group !== "mainland" && group !== "all") {
  console.error("--group must be mainland or all");
  process.exit(2);
}
const outPath = path.resolve(outArg || path.join(__dirname, "county_morph", group === "all" ? "fullmap" : "mainland", "morph_scores.csv"));

(async () => {
  if (!fs.existsSync(D3)) throw new Error("node_modules/d3 is missing. Run npm install first.");
  const browser = await chromium.launch(process.env.HEXMAP_CHROMIUM ? { executablePath: process.env.HEXMAP_CHROMIUM } : {});
  const rows = [], errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("https://cdnjs.cloudflare.com/**", (route) => route.fulfill({ path: D3, contentType: "application/javascript" }));
    await page.goto(pathToFileURL(path.join(ROOT, "county_morph.html")).href);
    await page.waitForFunction(() => window.countyMorph, null, WAIT);
    if (errors.length) throw new Error("page errors: " + errors.join(" | "));
    const layouts = await page.evaluate(() => window.countyMorph.layouts);
    for (const id of layouts) {
      for (const mode of ["linear", "forsch"]) {
        const started = Date.now();
        const raster = await page.evaluate(([g, l, m]) => {
          const cm = window.countyMorph;
          if (m === "linear") { cm.setMode("linear"); cm.setView(g, l); } else cm.setMode(m);
          return cm.mode === m ? cm.view.raster : null;
        }, [group, id, mode]);
        if (!raster) throw new Error(`could not switch ${id} to ${mode} (is evidence/data/county_forsch_data.js missing?)`);
        await page.waitForFunction((m) => window.countyMorph.scoresByMode[m], mode, WAIT);
        const scoreSeconds = (Date.now() - started) / 1000;
        const frames = await page.evaluate((m) => window.countyMorph.scoresByMode[m], mode);
        const counties = await page.evaluate(() => window.countyMorph.counties.length);
        const ready = await page.evaluate(() => window.countyMorph.forschReady);
        for (const f of frames) {
          rows.push([id, mode, f.t.toFixed(2), f.overlap.toFixed(3), f.crossing, f.area.toFixed(4)]);
        }
        const peak = Math.max(...frames.map((f) => f.overlap));
        console.log(`${id.padEnd(30)} ${mode.padEnd(7)} ${counties} counties${mode === "forsch" ? ` (${ready} with keyframes)` : ""}, ` +
          `${frames.length} frames, overlap peak ${peak.toFixed(1)}%, ` +
          `t=0 ${frames[0].overlap.toFixed(3)}%, t=1 ${frames[frames.length - 1].overlap.toFixed(3)}%`);
        // Render timing: the page's render(t) over the same 101 frames, one per animation frame.
        const timing = await page.evaluate(async () => {
          const cm = window.countyMorph, started = performance.now();
          for (let k = 0; k <= 100; k++) {
            cm.render(k / 100);
            await new Promise((resolve) => requestAnimationFrame(resolve));
          }
          const wall = (performance.now() - started) / 101, render = cm.renderMs();
          cm.render(0);
          return { render, wall };
        });
        console.error(`${id.padEnd(30)} ${mode.padEnd(7)} raster ${raster.width} x ${raster.height}, scoring ${scoreSeconds.toFixed(1)} s, ` +
          `mean render ${timing.render.toFixed(1)} ms per frame (${timing.wall.toFixed(1)} ms per animation frame)`);
      }
    }
  } finally {
    await browser.close();
  }
  if (errors.length) throw new Error("page errors: " + errors.join(" | "));
  const header = "layout,method,t,overlap_pct,self_crossing_districts,area_change_rate";
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, [header, ...rows.map((r) => r.join(","))].join("\n") + "\n");
  console.log(`wrote ${rows.length} rows to ${path.relative(ROOT, outPath).split(path.sep).join("/")}`);
})().catch((e) => {
  console.error(e.message || e);
  process.exitCode = 1;
});
