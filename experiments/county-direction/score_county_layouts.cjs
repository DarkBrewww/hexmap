// County morph scores for the layouts of this experiment, read from the county morph page.
//
//   node experiments/county-direction/score_county_layouts.cjs [OUT.csv]
//   (default out: experiments/county-direction/county_morph.csv)
//
// evidence/county_morph_scores.cjs scores the layouts baked into evidence/data/county_morph_data.js.
// This script scores other layouts without changing that file: it copies county_morph.html and
// evidence/data/county_forsch_data.js into experiments/county-direction/work/, next to the data file
// that evidence/build_county_morph_data.py wrote there (work/evidence/data/county_morph_data.js), and
// opens the copy. The page code is the same bytes, and it finds its data by the same relative paths.
//
// For every layout it makes the same calls as evidence/county_morph_scores.cjs (mainland group, Linear
// then Forsch hybrid, the page's own 101 frames) and writes the same columns. Before writing, it checks
// that every "<id>-start" layout scores exactly as <id> does in
// evidence/county_morph/mainland/morph_scores.csv.
//
// HEXMAP_CHROMIUM, if set, is the Chromium executable to use instead of Playwright's own.
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

const HERE = __dirname;
const ROOT = path.resolve(HERE, "..", "..");
const WORK = path.join(HERE, "work");
const D3 = path.join(ROOT, "node_modules", "d3", "dist", "d3.min.js");
const REFERENCE = path.join(ROOT, "evidence", "county_morph", "mainland", "morph_scores.csv");
const outPath = path.resolve(process.argv[2] || path.join(HERE, "county_morph.csv"));
const WAIT = { timeout: 30 * 60 * 1000 };

(async () => {
  if (!fs.existsSync(D3)) throw new Error("node_modules/d3 is missing. Run npm install first.");
  const dataFile = path.join(WORK, "evidence", "data", "county_morph_data.js");
  if (!fs.existsSync(dataFile)) throw new Error("Build the data first: python evidence/build_county_morph_data.py ... --out " + path.relative(ROOT, dataFile));
  fs.copyFileSync(path.join(ROOT, "county_morph.html"), path.join(WORK, "county_morph.html"));
  fs.copyFileSync(path.join(ROOT, "evidence", "data", "county_forsch_data.js"), path.join(WORK, "evidence", "data", "county_forsch_data.js"));

  const browser = await chromium.launch(process.env.HEXMAP_CHROMIUM ? { executablePath: process.env.HEXMAP_CHROMIUM } : {});
  const rows = [], errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("https://cdnjs.cloudflare.com/**", (route) => route.fulfill({ path: D3, contentType: "application/javascript" }));
    await page.goto(pathToFileURL(path.join(WORK, "county_morph.html")).href);
    await page.waitForFunction(() => window.countyMorph, null, WAIT);
    if (errors.length) throw new Error("page errors: " + errors.join(" | "));
    const layouts = await page.evaluate(() => window.countyMorph.layouts);
    for (const id of layouts) {
      for (const mode of ["linear", "forsch"]) {
        const shown = await page.evaluate(([l, m]) => {
          const cm = window.countyMorph;
          if (m === "linear") { cm.setMode("linear"); cm.setView("mainland", l); } else cm.setMode(m);
          return cm.mode === m ? cm.view.layout : null;
        }, [id, mode]);
        if (shown !== id) throw new Error(`could not switch ${id} to ${mode}`);
        await page.waitForFunction((m) => window.countyMorph.scoresByMode[m], mode, WAIT);
        const frames = await page.evaluate((m) => window.countyMorph.scoresByMode[m], mode);
        for (const f of frames) rows.push([id, mode, f.t.toFixed(2), f.overlap.toFixed(3), f.crossing, f.area.toFixed(4)]);
        console.log(`${id.padEnd(40)} ${mode.padEnd(7)} ${frames.length} frames, overlap peak ${Math.max(...frames.map((f) => f.overlap)).toFixed(1)}%`);
      }
    }
  } finally {
    await browser.close();
  }
  if (errors.length) throw new Error("page errors: " + errors.join(" | "));

  // The starts are the layouts on main under another id: they must score the same.
  const reference = new Map();
  for (const line of fs.readFileSync(REFERENCE, "utf8").trim().split(/\r?\n/).slice(1)) {
    const cells = line.split(",");
    reference.set(cells.slice(0, 3).join(","), cells.slice(3).join(","));
  }
  let checked = 0, different = 0;
  for (const row of rows) {
    if (!row[0].endsWith("-start")) continue;
    const expected = reference.get([row[0].slice(0, -"-start".length), row[1], row[2]].join(","));
    if (expected === undefined) continue;
    checked++;
    if (expected !== row.slice(3).join(",")) different++;
  }
  console.log(`start check: ${checked} frames compared with ${path.relative(ROOT, REFERENCE).split(path.sep).join("/")}, ${different} different`);
  if (!checked || different) throw new Error("The starts do not score as the layouts on main.");

  const header = "layout,method,t,overlap_pct,self_crossing_districts,area_change_rate";
  fs.writeFileSync(outPath, [header, ...rows.map((r) => r.join(","))].join("\n") + "\n");
  console.log(`wrote ${rows.length} rows to ${path.relative(ROOT, outPath).split(path.sep).join("/")}`);
})().catch((e) => {
  console.error(e.message || e);
  process.exitCode = 1;
});
