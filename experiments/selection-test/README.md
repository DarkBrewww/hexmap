# Selection test: do the ranking rules pick low-overlap layouts?

The ranking score of `../weighted-ranking/` puts five layout metrics on one scale and takes their weighted mean. This test asks whether the layouts it ranks first are the ones with the least morph overlap, on layouts that no earlier test has seen.

Every rule, its picks, the yardstick and the predictions below were fixed before any of these layouts had a morph score. No rule was added afterwards.

## Layouts

Made by `make_pools.cjs` with the generator of `../weighted-ranking/`. The Transform values and the seeds were not used in any earlier experiment.

| Grid | Settings | Layouts |
| --- | --- | --- |
| Fixed NYU grid | Noise 0.05, 0.1, 0.2, 0.4 by Transform 0.1, 0.3, 0.5, 0.7, 0.9 by seeds 11 to 14 | 80 |
| Generated grid | the same, with Smooth 20, Shift none, flat-side | 65 (the generator rejects 15 settings for a self-crossing boundary) |

Four pools: on each grid, all its layouts (`mixed`) and its Noise 0.05 layouts alone (`good`, 20 and 19 layouts). The two grids are never ranked together, because they draw their hexagons at different sizes and that alone changes the overlap (`../grid-test/`).

## The four candidate rules

Two scales by two sets of weights.

| Scale | What it does |
| --- | --- |
| Fixed scale | Every term is divided by a reference value of the map, so 0 is ideal and 1 is about a random assignment. This is `../weighted-ranking/collection.js` as it is now. |
| Rescaled in pool | Every term runs from 0 (best layout of the pool) to 1 (worst). A term that is the same for every layout of the pool is left out. This is the rule of `../weighted-ranking-original/`. |

| Weights | Original movement | Adjacency | Orientation | Roughness | States split |
| --- | --- | --- | --- | --- | --- |
| Equal weights | 1 | 1 | 1 | 1 | 1 |
| Orientation 3 | 1 | 1 | 3 | 1 | 1 |

Why 3 for Orientation: `../contact-test/` measured both terms that are known to cause overlap. One unit of Orientation on the fixed scale is 90 degrees of direction error, which at 0.47 points per degree is about 42 points of Linear overlap peak. One unit of Adjacency is every neighbour pair losing contact, which at 0.012 points per pair over the 1,136 pairs is about 14 points. So a unit of Orientation moves the overlap about three times as much as a unit of Adjacency. The other three terms have no measured effect on the overlap and stay at 1.

Two references that are not candidates: Orientation alone, and three layouts drawn at random.

## Yardstick

For each pool, the layouts are ranked by Linear overlap peak, 1 for the lowest. A rule is judged by the **sum of the ranks of its three picks**. It beats chance when that sum is one that three random layouts reach in at most 5% of draws:

| Pool | Layouts | Rank sum that beats chance | As a mean rank |
| --- | --- | --- | --- |
| fixed-mixed | 80 | 55 or less | 18.3 |
| fixed-good | 20 | 15 or less | 5.0 |
| generated-mixed | 65 | 45 or less | 15.0 |
| generated-good | 19 | 14 or less | 4.7 |

The Forsch overlap peak is reported the same way, as a second view.

## The picks

Recorded in `picks.csv` before any morph score. Layout names without their `fixed-` or `gen-` prefix; `n0p05-t0p9-s13` is Noise 0.05, Transform 0.9, seed 13.

The last column is the pool check: the same ranking after three layouts are added to the pool that should not matter, the original NYU map and two layouts at Noise 0.8.

| Pool | Scale | Weights | Ranked first, second, third | With the three extra layouts |
| --- | --- | --- | --- | --- |
| fixed-mixed | fixed scale | equal weights | `n0p1-t0p9-s11`, `n0p1-t0p3-s11`, `n0p1-t0p9-s12` | same |
| fixed-mixed | fixed scale | Orientation 3 | `n0p1-t0p9-s11`, `n0p1-t0p3-s11`, `n0p05-t0p9-s13` | same |
| fixed-mixed | rescaled in pool | equal weights | `n0p05-t0p3-s14`, `n0p05-t0p1-s11`, `n0p1-t0p1-s11` | `n0p05-t0p3-s14`, `n0p1-t0p3-s11`, `n0p05-t0p9-s13` |
| fixed-mixed | rescaled in pool | Orientation 3 | `n0p05-t0p1-s11`, `n0p05-t0p3-s14`, `n0p05-t0p7-s14` | `n0p05-t0p3-s14`, `n0p05-t0p1-s11`, `n0p05-t0p9-s13` |
| fixed-mixed | reference | Orientation alone | `n0p05-t0p1-s11`, `n0p05-t0p3-s11`, `n0p05-t0p5-s11` | same |
| fixed-good | fixed scale | equal weights | `n0p05-t0p9-s13`, `n0p05-t0p9-s11`, `n0p05-t0p9-s12` | same |
| fixed-good | fixed scale | Orientation 3 | `n0p05-t0p9-s13`, `n0p05-t0p3-s14`, `n0p05-t0p9-s12` | same |
| fixed-good | rescaled in pool | equal weights | `n0p05-t0p3-s14`, `n0p05-t0p1-s11`, `n0p05-t0p7-s14` | `n0p05-t0p3-s14`, `n0p05-t0p9-s13`, `n0p05-t0p9-s11` |
| fixed-good | rescaled in pool | Orientation 3 | `n0p05-t0p1-s11`, `n0p05-t0p3-s11`, `n0p05-t0p3-s14` | `n0p05-t0p3-s14`, `n0p05-t0p1-s11`, `n0p05-t0p9-s13` |
| fixed-good | reference | Orientation alone | `n0p05-t0p1-s11`, `n0p05-t0p3-s11`, `n0p05-t0p5-s11` | same |
| generated-mixed | fixed scale | equal weights | `n0p1-t0p9-s14`, `n0p1-t0p7-s13`, `n0p05-t0p7-s11` | same |
| generated-mixed | fixed scale | Orientation 3 | `n0p1-t0p7-s13`, `n0p05-t0p7-s11`, `n0p1-t0p9-s14` | same |
| generated-mixed | rescaled in pool | equal weights | `n0p05-t0p7-s11`, `n0p1-t0p7-s13`, `n0p05-t0p7-s12` | `n0p05-t0p7-s11`, `n0p1-t0p9-s14`, `n0p1-t0p7-s13` |
| generated-mixed | rescaled in pool | Orientation 3 | `n0p05-t0p7-s11`, `n0p1-t0p7-s13`, `n0p05-t0p7-s12` | `n0p05-t0p7-s11`, `n0p1-t0p7-s13`, `n0p05-t0p9-s13` |
| generated-mixed | reference | Orientation alone | `n0p05-t0p9-s13`, `n0p05-t0p9-s12`, `n0p05-t0p5-s11` | same |
| generated-good | fixed scale | equal weights | `n0p05-t0p7-s11`, `n0p05-t0p7-s12`, `n0p05-t0p7-s14` | same |
| generated-good | fixed scale | Orientation 3 | `n0p05-t0p7-s11`, `n0p05-t0p7-s12`, `n0p05-t0p7-s14` | same |
| generated-good | rescaled in pool | equal weights | `n0p05-t0p7-s11`, `n0p05-t0p7-s12`, `n0p05-t0p1-s13` | `n0p05-t0p7-s11`, `n0p05-t0p9-s13`, `n0p05-t0p7-s12` |
| generated-good | rescaled in pool | Orientation 3 | `n0p05-t0p7-s11`, `n0p05-t0p7-s12`, `n0p05-t0p9-s13` | `n0p05-t0p7-s11`, `n0p05-t0p9-s13`, `n0p05-t0p9-s12` |
| generated-good | reference | Orientation alone | `n0p05-t0p9-s13`, `n0p05-t0p9-s12`, `n0p05-t0p5-s11` | same |

The pool check needs no morph score. On the fixed scale the three extra layouts change no ranking. With the rescaling in the pool they change the first three in all eight cases, although none of the three extra layouts is ever among them.

## Predictions

Written before the morph scores of these layouts were seen.

1. **Mixed pools:** all four candidates beat chance on both grids. Basis: `../layout-choice/`, where every set of weights kept away from the poor layouts.
2. **Good pools:** at most one of the eight cases (four candidates, two grids) beats chance. Basis: among good layouts the metrics do not order the overlap (`../grid-test/`: Spearman +0.09 across grids at Noise 0; `../fixed-grid-overlap/`: about +0.45 inside one Noise level).
3. **Orientation:** on the fixed scale, the picks of Orientation 3 have a mean Linear overlap peak no higher than the picks of equal weights, in each of the four pools. Basis: direction error is the stronger of the two causes of overlap.

No prediction is made for which of the two scales picks better.

## Steps

Run from the repository root. Needs the same setup as `../fixed-grid-overlap/` (`npm install`; set `HEXMAP_CHROMIUM` to a local Chrome to skip Playwright's browser download).

```sh
node experiments/selection-test/make_pools.cjs
node evidence/morph_scores.cjs experiments/selection-test/fixed_layouts.json experiments/selection-test/fixed_morph.csv
node evidence/morph_scores.cjs experiments/selection-test/generated_layouts.json experiments/selection-test/generated_morph.csv
python experiments/selection-test/analyze_selection.py
```

`make_pools.cjs` writes the two layout files for the morph viewer, `layouts_manifest.csv` (every layout with its five terms, raw and on the fixed scale) and `picks.csv`. The layouts are seeded, so every run writes the same ones.

## Results

See `results/selection_test.html`. None of the three predictions held as written; the second and the third missed narrowly.

| Prediction | Held | Observed |
| --- | --- | --- |
| 1. Mixed pools: all four candidates beat chance on both grids | no | 6 of 8 cases. Both misses are equal weights on the fixed grid, with rank sums of 65 and 59 where 55 was needed. |
| 2. Good pools: at most one of the eight cases beats chance | no | 2 of 8: the fixed scale with equal weights on the fixed grid (15, the limit) and the rescaling with Orientation 3 on the generated grid (13, limit 14). |
| 3. Fixed scale: Orientation 3 picks no worse than equal weights, in each pool | no | Better in one pool (9.25% against 9.37%), the same three picks in two, and 0.01 points worse in one (9.01% against 9.00%). |

- **Every rule keeps away from the poor layouts.** In the mixed pools no candidate picked a layout from the worse half.
  - Fixed grid: the worst pick is 40th of 80, at 9.74%, in a pool that runs from 8.78% to 15.76%. The picks average 9.17% to 9.37%.
  - Generated grid: the worst pick is 28th of 65, at 10.62%, in a pool that runs from 9.82% to 17.61%. The picks average 10.11% to 10.23%.
- **No rule finds the best layouts reliably.** Among the Noise 0.05 layouts, 6 of the 8 cases do no better than three random layouts. The picks average 0.2 to 0.4 points above the lowest layout of their pool, and the pools themselves span 0.7 and 1.0 points.
- **Orientation alone does as well as any candidate.** It beats chance in both mixed pools, by the Linear peak and by the Forsch peak. Giving Orientation a weight of 3 helps the rescaling rule (3 of 4 pools against 1 of 4) and does not change the count on the fixed scale (2 of 4 either way).
- **The two scales pick about equally well, but only the fixed scale gives the same answer twice.** Adding three layouts that are never picked changes the first three of the rescaling rule in all 8 cases and of the fixed scale in none. The rescaling rule's rank sum then moves either way: on the generated grid, from 19 to 8 with Orientation 3 and from 19 to 35 with equal weights. How well it picks depends on what else is in the pool.
- **The candidates do worse on the Forsch hybrid.** By the Forsch overlap peak, 1 of the 16 cases beats chance.

In short: any of the rules is a safe way to set the poor layouts aside. For the last step, among the good ones, the overlap has to be measured, which takes a few seconds per layout.

## What is stored

| In the repository | Purpose |
| --- | --- |
| `make_pools.cjs`, `analyze_selection.py` | The scripts for the steps above. The generator and the fixed scale are those of `../weighted-ranking/`; the rescaling rule is written out in `make_pools.cjs`. The analysis uses the plotting code of `../swap-test/analyze_swaps.py`. |
| `layouts_manifest.csv` | Every layout with its settings, its pools and its five terms. |
| `picks.csv` | The first three layouts of every rule in every pool, with and without the three extra layouts. |
| `fixed_morph.csv`, `generated_morph.csv` | The morph page's 101 frames per layout and method. |
| `results/` | The report and the tables behind it. `analyze_selection_output.txt` is what the analysis prints. |

The two layout files are written again by `make_pools.cjs`, so they are not stored.

## Limits

- Four pools and three picks per rule: a rule beats chance in a pool by luck about once in twenty.
- One generator and one map. The good pools have 20 and 19 layouts.
- The Linear overlap peak is the yardstick. Nothing here says which layout reads best as a map.
- The score is not built for the overlap alone: three of its five terms stand for other qualities of the map.
- Layouts of the two grids are never compared with each other, because their hexagons are drawn at different sizes.
