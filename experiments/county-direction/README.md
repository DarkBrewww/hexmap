# Direction error on the county layouts

On the districts, raising direction error raised the morph overlap (`../swap-test/`). This folder asks whether that carries over to the 3,108 mainland counties, using the county morph page `county_morph.html`.

There are two parts. Both score the mainland group, as the county headline numbers in `evidence/` do.

## Part A: across layouts

Do county layouts with more direction error overlap more?

- The three county layouts on main: `generator-default`, `meulemans-states-p5-d5-s1` (state walls) and `meulemans-nostates-p5-d5-s1` (no walls).
- More generator layouts from `county_sweep.cjs`: Noise 0, 0.2, 0.4 by Transform 0, 0.5, 1, with the other settings at their defaults. Noise 0 with Transform 1 is `generator-default` again and is checked cell by cell.

The layouts are on nine grids (the three Transform 0 layouts share one), so hex size and footprint differ between them. This part can only show whether the two go together.

## Part B: swaps

Does the overlap follow when direction error is changed on purpose?

Each of the three layouts on main is a start and keeps its own cells. One step swaps the cells of two mainland counties whose cells touch. Alaska and Hawaii are never touched.

| Arm | Each swap |
| --- | --- |
| Lower direction error | drawn from the 5 swaps that lower direction error most |
| Raise direction error | drawn from the 5 swaps that raise direction error most |
| Random swaps | any two mainland counties in touching cells |

Seeds 1, 2 and 3 for each arm, scored after 75, 150, 300 and 600 swaps. There are about seven times as many counties as districts, so 600 swaps here move about the same share of the map as 80 did there. A run that has no allowed swap left also keeps the layout where it stopped.

Direction error is `dir_mean` of `evidence/evaluate_layouts.py --group mainland`: over the 8,732 pairs of mainland counties that share a border, the angle between the direction from one centroid to the other and the direction from one cell to the other, averaged over the pairs.

What the swaps did to direction error, before any morph score was seen:

| Start | Direction error (degrees) | Lower arm | Raise arm, 600 swaps | Random arm, 600 swaps |
| --- | --- | --- | --- | --- |
| generator | 25.2 | to 24.2, stops after 236 to 245 swaps | to 50.3 | to 37.3 to 38.0 |
| state walls | 27.8 | to 25.4, stops after 395 to 405 swaps | to 52.1 | to 39.5 to 40.2 |
| no walls | 25.6 | to 24.1 to 24.2, stops after 279 to 304 swaps | to 50.1 | to 37.3 to 37.7 |

The lower arm stops early because no swap of two touching counties lowers direction error any further.

## Predictions

Written before the county morph scores of these layouts were seen. The district rates are from `../swap-test/`: per 10 degrees of direction error, the Linear overlap peak rose 4.8 points, the Linear mean 2.9, the Forsch peak 4.1 and the Forsch mean 2.0.

1. Raise arm: the Linear peak is higher than at the start, from each of the three starts, at the last checkpoint.
2. Random arm: direction error goes up, and so does the Linear peak, from each start.
3. Over all swap layouts, the slope of the Linear peak change on the direction-error change is positive. If the district result carries over in size, it is between half and twice the district rate: 2.4 to 9.5 points per 10 degrees.
4. Lower arm: on the districts, lowering direction error reduced the overlap only on the layout that started poor. All three county starts are at the low end (8.8% to 10.0% Linear peak), so the expectation is that the overlap falls by less than the rate predicts, or does not fall.
5. Part A: across the layouts, direction error and the Linear peak are positively related (Spearman above 0).

## Steps

Run from the repository root. Needs `npm install`, and `HEXMAP_CHROMIUM` set to a local Chrome to skip Playwright's browser download.

```sh
node experiments/county-direction/county_sweep.cjs
node experiments/county-direction/county_swaps.cjs
python evidence/build_county_morph_data.py experiments/county-direction/county_sweep.json experiments/county-direction/county_swaps.json --out experiments/county-direction/work/evidence/data/county_morph_data.js
node experiments/county-direction/score_county_layouts.cjs
python evidence/evaluate_layouts.py experiments/county-direction/county_sweep.json experiments/county-direction/county_swaps.json --regions evidence/data/county_regions.json --group mainland --morph "" --out experiments/county-direction/metrics
python experiments/county-direction/analyze_county.py
```

`score_county_layouts.cjs` scores the layouts on a copy of `county_morph.html`, so the page and its data in `evidence/` are left as they are. Before it writes, it checks that the three starts score exactly as `evidence/county_morph/mainland/morph_scores.csv`.

The layout metrics are computed without the morph scores (`--morph ""`), so the two long steps can run side by side; the analysis reads the overlap from `county_morph.csv`.

## Results

See `results/county_direction.html`. All five predictions held.

| Prediction | Observed |
| --- | --- |
| 1. Raise arm: Linear peak higher from each start | +16.8 to +17.0 points after 600 swaps (direction error +24 to +25 degrees) |
| 2. Random arm: direction error and Linear peak both up | +12 degrees and +9.7 to +10.0 points after 600 swaps |
| 3. Slope between 2.4 and 9.5 points per 10 degrees | 6.4 points per 10 degrees over the 103 swap layouts (r 0.99) |
| 4. Lower arm: overlap falls by less than the rate predicts, or not at all | +0.6, 0.0 and +0.5 points, with direction error down 1.1 to 2.4 degrees |
| 5. Part A: positive relation across layouts | Spearman +0.94 over 11 layouts |

- **The district result carries over to the counties.** Raising direction error raises the overlap from all three county layouts, and for every overlap measure the county slope is 1.3 to 1.4 times the district one:

  | Overlap | Districts, per 10 degrees | Counties, per 10 degrees |
  | --- | --- | --- |
  | Linear peak | 4.8 | 6.4 |
  | Linear mean | 2.9 | 3.7 |
  | Forsch peak | 4.1 | 5.7 |
  | Forsch mean | 2.0 | 2.8 |

- **Lowering direction error does not reduce the overlap on these layouts.** No swap of two touching counties lowers it by more than 1.1 to 2.4 degrees, and the overlap then stays the same or rises a little. On the districts, lowering helped only the layout that started poor; the three county layouts all start at the low end.
- **Across layouts the picture is the same.**
  - The 11 layouts of Part A run from 25.2 degrees and 8.6% Linear peak to 39.7 degrees and 18.7%. The line through them rises 6.7 points per 10 degrees, close to the 6.4 of the swaps.
  - Most of that spread is between Noise levels.
  - The state-walls layout (27.8 degrees, 10.0%) sits with the generator's Noise 0.2 layouts (27.5 to 28.1 degrees, 9.9% to 10.2%).

Added after these results (not tested): random swaps raise the overlap more per degree than the raise arm does (0.81 against 0.69 points per degree at 600 swaps), and they also separate more touching neighbour pairs per degree (122 against 87). Over the swap layouts, the change in the number of touching pairs alone fits the Linear peak change slightly better than mean direction error does (R squared 0.987 against 0.972; 0.991 together). This is the same lead as in `../swap-test/`. `../contact-test/` tests it on the districts.

## What is stored

| In the repository | Purpose |
| --- | --- |
| `county_sweep.cjs`, `county_swaps.cjs`, `score_county_layouts.cjs`, `analyze_county.py` | The scripts for the steps above. |
| `county_sweep_manifest.csv`, `county_swaps_manifest.csv` | Every layout with its settings or its start, arm, seed and number of swaps. |
| `county_morph.csv` | The county morph page's 101 frames per layout and method. |
| `metrics/layout_metrics.csv` | One row per layout with every layout metric. |
| `results/` | The report and the tables behind it. `analyze_county_output.txt` is what the analysis prints. |

The layout files (`county_sweep.json`, `county_swaps.json`), the `work/` folder and the other outputs of `evaluate_layouts.py` are large and are written again by the steps above, so they are not stored. The analysis runs from the stored files and `../swap-test/results/swap_results.csv`.

## Limits

- Three starts and three seeds per arm; checkpoints of one run are not independent.
- The raise arm takes direction error to about 50 degrees, above every layout of Part A.
- Part A has 11 layouts on nine grids.
- Mainland counties only.
