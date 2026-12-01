# Hex Map Layouts: weighted ranking prototype

A browser application for generating, ranking, and comparing hexagonal layouts of the 119th U.S. congressional districts. It supports a McNeill-and-Hale-based generation pipeline and district reassignment on the fixed NYU Congressional District Health Dashboard grid.

This folder is a copy of `hex-layouts/` with a different ranking score. Generation is unchanged: the same parameters produce the same layouts as `hex-layouts/`. The copy has no data of its own: the page loads `hex-layouts/data.js` and the tests read `hex-layouts/data.json`.

**Which folder to use.** This folder holds the current score: every metric is on a fixed scale, so a layout's score does not depend on the other layouts in the batch. Use it for ranking. `../weighted-ranking-original/` holds the earlier score, which rescales every metric from 0 to 1 within the batch; it is kept to reproduce rankings made with that score and to compare the two rules. The layouts and their raw metrics are the same in both.

## Differences from `hex-layouts/`

| | `hex-layouts/` | This copy |
| --- | --- | --- |
| Scored metrics | Distance, Adjacency, Orientation, Roughness | Original movement, Adjacency, Orientation, Roughness, States split |
| Distance | Scored | Shown in the comparison table, not scored |
| States split | Not computed | Computed for every layout and the NYU reference |
| Score | Sum of weight x raw metric | Each metric on a fixed scale (0 ideal, 1 about a random assignment), then the weighted mean |
| Export | `metrics`, `weightedCost`, four `weights` | Adds `stateMetrics` per candidate and a file-level `scoring` block; five `weights`. The morph viewer imports it unchanged. |

Files that differ from `hex-layouts/`: `jobs.js`, `collection.js`, `app.js`, `index.html`, `collection-tests.cjs`, `integration-tests.cjs`, `export-integration-tests.cjs`, and this README. New files: `state-structure-tests.cjs`, `weights-demo.cjs` and `scale-check.cjs`. `engine.js`, `worker.js` and `style.css` are identical. `engine-tests.cjs` and `fixed-target-tests.cjs` differ only in where they read the data from. The data snapshots and `prepare-data.mjs` are not copied.

## Requirements and usage

A modern browser is sufficient to view the supplied data and generate layouts. The application has no CDN dependencies and does not require Java, Node.js, or a package installation for browser use.

Serve the repository root with any static HTTP server, because the page loads its data from `hex-layouts/`. For example, with Python 3 installed:

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open [http://127.0.0.1:8000/experiments/weighted-ranking/](http://127.0.0.1:8000/experiments/weighted-ranking/). HTTP serving enables background computation in a Web Worker. Opening `index.html` directly uses a main-thread fallback, which may make the interface less responsive during generation.

The morph comparison remains available at the root URL and the original tool at `/hex-layouts/`. Export layouts here, then import the JSON file using **Import layout JSON** in the morph viewer.

1. Choose **Generated grid** or **Fixed NYU grid**.
2. Enter comma-separated parameter values and select **Generate layouts**.
3. Compare candidates with **Original geography** or **Original NYU hex map**.
4. Adjust the five ranking weights and select **Update ranking**. This changes the ordering, not the generated geometry or raw metrics.
5. Use **Save** to collect candidates in **Saved layouts**. **View** previews a saved candidate; **Remove** removes that saved copy.

State colors remain consistent across views. **Highlight state** isolates a state's districts without changing assignments or metrics.

## Generation modes

### Generated grid

The implementation follows the main steps of McNeill and Hale's *Generating Tile Maps*: centroid perturbation, synchronous position updates, boundary transformation and smoothing, exact-count grid fitting, and minimum-cost assignment with the Hungarian algorithm.

| Parameter | Meaning |
| --- | --- |
| Noise | Deterministic random centroid displacement, from 0 to 2. Zero disables perturbation. |
| Transform | Interpolation between original and transformed centroid positions, from 0 to 1. |
| Smooth | Boundary basis-function count: 3 to 128, or 0 to disable smoothing. Fewer basis functions generally produce a smoother boundary. |
| Shift | Half-step grid offset: `none`, `x`, `y`, or `xy`. |
| Hex orientation | Flat-side, with vertical sides, or flat-base, with horizontal bases. |

The 433 mainland districts use a common containing boundary. Alaska and Hawaii are placed near their projected insets on the same lattice, with the same hex size. This inset placement is an application-specific adaptation. The mainland boundary is the largest exterior Census ring, resampled to 512 points; small offshore components and holes do not constrain generation.

The random seed is 42. The same Noise value uses a shared perturbation sample across other parameter choices and both modes. Distinct parameter combinations can produce identical arrangements.

### Fixed NYU grid

This mode preserves the original NYU grid's 436 occupied cells, orientation, spacing, and drawn radius. Only district assignments change. The original grid is aligned to the geographic map once, using the morph viewer's uniform scale, translation, and vertical flip; it is not refitted for each candidate.

Noise and Transform use the same mainland centroid transformation as generated mode. A single Hungarian assignment then minimizes squared distance from all 436 transformed district centers to the fixed cells. There are no state or inset assignment restrictions. Smooth, Shift, and orientation are locked. Roughness is constant because the occupied-cell geometry does not change.

## Metrics and ranking

All five scored metrics are lower-is-better and include all 436 districts.

| Metric | Definition |
| --- | --- |
| Original movement | Mean distance from original geographic centroids to assigned cell centers, divided by the original mainland grid reference step in both modes. |
| Adjacency | Mean fraction of each district's original neighbors that are no longer adjacent. |
| Orientation | Mean angular error to original geographic neighbors, averaged within each district and then across districts, in radians. |
| Roughness | Occupied-grid perimeter divided by the perimeter of an equal-area circle, minus one. Drawing gaps between individual hexagons are excluded. |
| States split | Number of states whose cells do not form one connected group of adjacent hexes, as in `evidence/layout_scores.py` and `evidence/evaluate_layouts.py`. |

**Distance** is reported but not scored: mean distance from transformed centroids to assigned cell centers, divided by the same reference step. It excludes the movement introduced by Transform itself, and the original NYU reference uses untransformed geographic centers, so it is not like-for-like between the reference and the candidates.

The score puts every metric on a fixed scale, where 0 is ideal and 1 is about what a random assignment gives:

| Metric | Scaled as | Reference on this map |
| --- | --- | --- |
| Original movement | Divided by the mean distance between two districts. | 13.14 reference steps |
| Adjacency | As it is: a share between 0 and 1. | 1 |
| Orientation | Divided by a quarter turn. | 1.571 radians |
| Roughness `r` | `r / (1 + r)`: the outline's excess over a circle as a share of the outline. | none |
| States split | Divided by the number of states with two or more districts. | 44 |

- The score is the weighted mean of the scaled values. Lower is better.
- The reference values come from the map alone (`scoreReference` in `jobs.js`). A layout's score is the same in every batch, in the saved group and next to the original NYU reference, and it does not change when layouts are added or removed.
- Over 200 random assignments on the NYU cells, the four referenced metrics average 13.0 reference steps, 0.986, 1.567 radians and 43.9 states. So 1 is close to a random assignment.
- The scaled metrics do not span the same range. Among 126 layouts on the NYU grid, States split spans 0.18 to 0.59, Orientation 0.34 to 0.53, Adjacency 0.42 to 0.57 and Original movement 0.251 to 0.257. With equal weights, the metrics with a wider range decide more. The weights are there to change that.
- Roughness is the same for every layout on the fixed NYU grid. It adds the same amount to each of them and does not change their order.

The earlier score, kept in `../weighted-ranking-original/`, rescales each metric from 0 (best layout in the batch) to 1 (worst). The ranking then depends on which layouts are in the batch. `node scale-check.cjs` runs both rules on stored layouts (`scale-check-output.txt`): among the 126 layouts, adding the NYU map changed the first-ranked layout for 45% of 20,000 random weight sets under the earlier rule, and for none under this one.

A lower score alone does not establish better geographic fidelity. Ranking weights apply after assignment; they do not change the Hungarian objective or optimize the metrics jointly.

`node weights-demo.cjs` prints which layout of the default batch ranks first under several weight settings.

## Saved layouts and JSON exports

**Export JSON** offers two scopes for the active batch:

- **All layouts:** every accepted candidate, in current rank order.
- **Selected layouts:** checked candidates, in current rank order, retaining their displayed rank numbers. The order of checkbox clicks does not affect export order.

**Export saved group** exports the saved collection in its current weighted rank order. Saved groups can combine modes and generation batches. Candidate IDs in a saved export are unique across batches; `sourceCandidateId` and `sourceBatchId` preserve their original identities. A mixed group has file-level `mode: "mixed"`, while each candidate retains its own mode.

Saving and checking for partial export are separate actions. Saved candidates are independent snapshots and survive mode changes or new generation batches. They are held in memory and are cleared when the page is reloaded. Export them before leaving the page.

Exports use `hex-layout-lab-v2` and contain district assignments, grid geometry, parameters, metrics, and source metadata. Each candidate also carries `stateMetrics.statesSplit` (the list of split states), `scoreReference` (what its metrics are divided by) and `weightedCost` (its score); the file-level `scoring` block records the rule and the reference values. They can be imported by Hexmap Morph Comparison without changing their coordinates. The saved collection is limited to 512 candidates; exports larger than 64 MiB are rejected to match the morph viewer's import limit.

## Data and coordinates

The supplied snapshot contains 435 congressional districts and the District of Columbia from the Census `cb_2024_us_cd119_20m` geometry used by the morph viewer. Original adjacency comes from shared Census boundary segments; corner-only contacts and water connections are not added.

Coordinates use the unchanged defaults of `d3.geoAlbersUsa()` and representative centers from `d3.geoPath(projection).centroid(feature)`. Screen coordinates increase rightward and downward. Source geography, generated candidates, and the fixed NYU reference share these coordinate units. Generated hex size may differ from the NYU grid.

The NYU layout is the design of the Department of Population Health, NYU Langone Health, Congressional District Health Dashboard. Preserve that attribution when sharing derived figures or data, and check the dashboard's terms and permissions before publication.

## Validation and limitations

- Every accepted layout assigns each district exactly once to a unique, finite cell on a regular hexagonal lattice with disjoint tile interiors.
- These checks do not guarantee preserved adjacency, a connected footprint, absence of holes, or an optimal layout.
- Generated containing boundaries with self-intersections are rejected.
- Grid fitting is bounded to 50 iterations. A failed combination does not prove that no suitable grid exists.
- A batch tests the Cartesian product of the supplied parameter values, up to 512 combinations. It does not enumerate all district-to-cell permutations or all optimal assignments.
- Boundary sampling, numerical implementation, and inset handling are adaptations; this is not the authors' official software or a claim of pixel-identical reproduction of their demonstration.
- State colors use a deterministic HSL rule: `H = (150 + 137.508 * i) % 360`, `S = 36%`, `L = 68%`, with `i` the zero-based index of the sorted state abbreviations. These colors are not NYU's palette or thematic data. Similar hues can be difficult to distinguish; use state highlighting when necessary.

## Project structure

| File | Purpose |
| --- | --- |
| `index.html`, `style.css`, `app.js` | Interface, map rendering, controls, ranking, and downloads. |
| `engine.js` | Generation algorithm, geometric validation, and metrics. |
| `jobs.js` | Full-map assembly, fixed-cell reassignment, NYU reference evaluation, split states, and the score's reference values. |
| `collection.js` | Score terms, their fixed scale, ranking, selection, and saved-layout snapshots. |
| `worker.js` | Background batch processing. |
| `../../hex-layouts/data.js`, `data.json` | Input snapshots, shared with `hex-layouts/`. |
| `*-tests.cjs` | Algorithm, geometry, collection, state structure, and export compatibility checks. |
| `weights-demo.cjs` | Prints the first-ranked layout of the default batch under several weight settings. |
| `scale-check.cjs`, `scale-check-output.txt` | Compares the fixed scale with a rescaling over the batch, on stored layouts. |

## Development

Use Node.js 18 or newer to run the checks from this directory:

```sh
node engine-tests.cjs
node integration-tests.cjs
node fixed-target-tests.cjs
node collection-tests.cjs
node state-structure-tests.cjs
```

For a larger generated-layout sweep:

```sh
node integration-tests.cjs --full
```

The export compatibility check uses the morph viewer's `layout-import.js`, which is two directories up from this copy:

```sh
node export-integration-tests.cjs --morph-dir ../..
```

The data snapshots are rebuilt in `hex-layouts/`; see its README.

## References

- McNeill, G. and Hale, S. A. (2017). *Generating Tile Maps*. [DOI: 10.1111/cgf.13200](https://doi.org/10.1111/cgf.13200). [Authors' demonstration](https://gjmcn.github.io/tile-maps-eurovis-demo/).
- Department of Population Health, NYU Langone Health. [Congressional District Health Dashboard](https://www.congressionaldistricthealthdashboard.org/). Hex layout accessed September 26, 2026.
- U.S. Census Bureau. [2024 cartographic boundary files: congressional districts](https://www2.census.gov/geo/tiger/GENZ2024/shp/).
