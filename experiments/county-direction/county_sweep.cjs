/* County layouts from the generator at several settings, for the across-layouts check.
 *
 *   node experiments/county-direction/county_sweep.cjs [--noise 0,0.2,0.4] [--transform 0,0.5,1] [--out FILE]
 *
 * Each setting is one call of Jobs.runOne on evidence/data/county_regions.json, as
 * evidence/county_generated_layout.cjs makes for the defaults (smooth 20, no shift, flat-side, seed 42).
 * Noise 0 with Transform 1 is that default layout again, and is checked against
 * evidence/data/county_generated_default.json cell by cell. A setting the generator rejects is listed
 * in the manifest with its error. Identical assignments are kept once.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');

const ROOT = path.resolve(__dirname, '..', '..');
const Jobs = require(path.join(ROOT, 'hex-layouts', 'jobs.js'));
const {values} = parseArgs({options: {
  noise: {type: 'string', default: '0,0.2,0.4'},
  transform: {type: 'string', default: '0,0.5,1'},
  out: {type: 'string', default: path.join(__dirname, 'county_sweep.json')}
}});
const list = text => text.split(',').map(s => Number(s.trim()));
const token = x => String(x).replace('.', 'p');
const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'evidence', 'data', 'county_regions.json'), 'utf8'));
const reference = JSON.parse(fs.readFileSync(path.join(ROOT, 'evidence', 'data', 'county_generated_default.json'), 'utf8')).candidates[0];

const candidates = [], manifest = [], seen = new Map();
for (const noise of list(values.noise)) for (const transform of list(values.transform)) {
  const id = `county-n${token(noise)}-t${token(transform)}`;
  const parameters = {noise, transform, smooth: 20, shift: 'none', shape: 'flat-side', seed: 42};
  const started = Date.now();
  let result;
  try { result = Jobs.runOne(data, parameters); }
  catch (error) {
    manifest.push([id, noise, transform, 'failed', '', String(error.message).replace(/[,\r\n]+/g, ' ')].join(','));
    console.log(`${id}: failed (${error.message})`);
    continue;
  }
  const cells = result.cells.map(c => ({id: c.id, q: c.q, r: c.r}));
  const signature = cells.map(c => `${c.id}:${c.q},${c.r}`).sort().join(';');
  const duplicate = seen.get(signature) || '';
  if (noise === 0 && transform === 1) {
    const at = new Map(reference.cells.map(c => [c.id, c]));
    const same = cells.length === reference.cells.length && cells.every(c => at.get(c.id).q === c.q && at.get(c.id).r === c.r);
    console.log(`${id}: ${same ? 'same cells as' : 'DIFFERENT from'} evidence/data/county_generated_default.json`);
    if (!same) process.exitCode = 1;
  }
  manifest.push([id, noise, transform, duplicate ? 'duplicate' : 'ok', duplicate, ''].join(','));
  console.log(`${id}: ${cells.length} counties in ${((Date.now() - started) / 1000).toFixed(1)} s, step ${result.step.toFixed(3)}` + (duplicate ? `, same assignment as ${duplicate}` : ''));
  if (duplicate) continue;
  seen.set(signature, id);
  candidates.push({id, parameters, grid: {origin: result.grid.origin, step: result.step, shape: result.grid.shape}, cells});
}

fs.writeFileSync(values.out, JSON.stringify({format: 'hex-layout-lab-v2', mode: 'generated',
  source: {regions: 'evidence/data/county_regions.json', sourceSha256: data.metadata.sourceSha256}, candidates}) + '\n');
const manifestPath = values.out.replace(/\.json$/, '') + '_manifest.csv';
fs.writeFileSync(manifestPath, ['id,noise,transform,status,duplicate_of,error', ...manifest].join('\n') + '\n');
console.log(`${candidates.length} layouts\nwrote ${path.relative(ROOT, values.out)} and ${path.relative(ROOT, manifestPath)}`);
