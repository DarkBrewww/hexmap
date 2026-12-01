# Direction-error swap test

Across the fixed-grid candidates, layouts with more direction error had more morph overlap (`../fixed-grid-overlap/`). That is a correlation. This test changes direction error on purpose and asks whether the overlap follows.

Every layout keeps the 436 NYU cells. One step swaps the cells of two districts whose cells touch, so the grid, the hexagon size and the set of occupied cells never change.

There are two tests. In short:

- Raising direction error raised the overlap from every start, also with mean movement held and with no neighbour pair reversed.
- Lowering it reduced the overlap only on the layout that started poor.
- The number of neighbour pairs turned by more than 90 degrees looked like a better explanation after the first test. The second test checked it, and it did not hold up.

The result pages are `results/swap_test.html` and `results/held_test.html`.

## Design

Three starting layouts from `../fixed-grid-overlap/`, rebuilt from their ids with `hex-layouts/jobs.js`:

| Start | Layout | Direction error (degrees) | Linear overlap peak |
| --- | --- | --- | --- |
| good | `fixed-n0-t1` | 30.2 | 8.9% |
| medium | `fixed-n0p2-t0-s3` | 35.0 | 11.5% |
| bad | `fixed-n0p4-t0-s4` | 44.9 | 17.3% |

From each start, four arms, each with seeds 1, 2 and 3, scored after 10, 20, 40 and 80 swaps:

| Arm | Each swap |
| --- | --- |
| Lower direction error | drawn from the 5 swaps that lower direction error most |
| Lower, movement held | the same, but only swaps that keep mean movement (centroid to cell) within 0.002 reference steps of the start |
| Raise direction error | drawn from the 5 swaps that raise direction error most |
| Random swaps | any two districts in touching cells |

The second arm separates direction error from movement. The random arm shows what an aimless swap does. On the good start the second arm runs out of allowed swaps after 43 to 52 swaps, so it has no 80-swap layout there.

Direction error is the metric of `evidence/evaluate_layouts.py` (`dir_mean`): for every pair of map neighbours, the angle between the direction from one centroid to the other and the direction from one cell to the other, averaged over the pairs.

Fixed before the morph scores were seen:

- per start and arm, the change of overlap at the last checkpoint, mean over the seeds;
- over all swap layouts, the least-squares slope of the overlap change on the direction-error change, alone and with the changes of mean movement and adjacency fitted alongside.

## Steps

Run from the repository root. Needs the same setup as `../fixed-grid-overlap/` (`npm install`; set `HEXMAP_CHROMIUM` to a local Chrome to skip Playwright's browser download).

```sh
node experiments/swap-test/make_swaps.cjs
node evidence/morph_scores.cjs experiments/swap-test/swaps.json experiments/swap-test/swaps_morph.csv
python evidence/evaluate_layouts.py experiments/swap-test/swaps.json --morph experiments/swap-test/swaps_morph.csv --out experiments/swap-test/swaps-metrics
python experiments/swap-test/analyze_swaps.py
```

The held test (below) runs after the first one, because its predictions use the first test's `results/swap_results.csv`:

```sh
node experiments/swap-test/make_swaps.cjs --arms fewer-reversed,more-reversed,lower-mean,raise-mean --out experiments/swap-test/held.json
node evidence/morph_scores.cjs experiments/swap-test/held.json experiments/swap-test/held_morph.csv
python evidence/evaluate_layouts.py experiments/swap-test/held.json --morph experiments/swap-test/held_morph.csv --out experiments/swap-test/held-metrics
python experiments/swap-test/analyze_held.py
```

What each step writes:

- `make_swaps.cjs` writes `swaps.json` (144 layouts the morph viewer can import) and `swaps_manifest.csv`. With the held arms it writes `held.json` (137 layouts) and `held_manifest.csv`. The swaps are seeded, so every run writes the same layouts.
- `analyze_swaps.py` writes `results/swap_results.csv` (one row per layout), `results/arm_summary.csv` (one row per start, arm and checkpoint) and `results/swap_test.html`.
- `analyze_held.py` writes `results/held_results.csv` and `results/held_test.html`.

The three starts score exactly as in `../fixed-grid-overlap/` (Linear peak 8.92%, 11.54%, 17.28%), and the direction error of `make_swaps.cjs` equals `dir_mean` of `evaluate_layouts.py` for every layout.

## What is stored

| In the repository | Purpose |
| --- | --- |
| `make_swaps.cjs`, `analyze_swaps.py`, `analyze_held.py` | The scripts for the steps above. |
| `swaps_manifest.csv`, `held_manifest.csv` | Every layout with its start, arm, seed, number of swaps, direction error, reversed pairs and movement. |
| `swaps_morph.csv`, `held_morph.csv` | The morph page's 101 frames per layout and method. |
| `swaps-metrics/layout_metrics.csv`, `held-metrics/layout_metrics.csv` | One row per layout with every layout metric and the overlap summary. |
| `results/` | The two reports and the tables behind them. `analyze_output.txt` and `analyze_held_output.txt` are what the two analysis scripts print. |

The layout files (`swaps.json`, `held.json`) and the other outputs of `evaluate_layouts.py` are large and are written again by the steps above, so they are not stored. The two analysis scripts run from the stored files alone.

## Results

Change of the Linear overlap peak from the start, in percentage points, after 80 swaps (40 for the movement-held arm on the good start), mean over the three seeds. The change of direction error, in degrees, is in brackets.

| Start | Lower direction error | Lower, movement held | Raise direction error | Random swaps |
| --- | --- | --- | --- | --- |
| good (8.9%) | **+1.5** (-3.0) | **+0.9** (-1.7) | +11.8 (+23.5) | +6.4 (+9.1) |
| medium (11.5%) | -1.0 (-6.0) | -1.2 (-5.4) | +10.6 (+21.3) | +4.8 (+6.6) |
| bad (17.3%) | -4.9 (-10.5) | -4.8 (-10.2) | +9.9 (+19.7) | +2.9 (+5.5) |

- Raising direction error made the overlap worse from every start. The Linear mean and both Forsch measures move the same way.
- Lowering it helped the bad layout a lot, the medium one a little, and made the good one worse.
- Holding mean movement fixed changed nothing, so movement does not explain the effect.
- Over all 141 swap layouts the Linear peak rises 4.8 points per 10 degrees of direction error (r 0.98). The slope is 3.2 with the changes of movement and adjacency fitted alongside.

So mean direction error is not the whole cause: on the good layout it can go down while the overlap goes up.

### Added after these results (exploratory)

On the good start, the lower arm fixed many small angles. But it also separated 51 map-neighbour pairs, and it turned 10 more pairs by more than 90 degrees (`dir_over_90`).

That count tracks the overlap better:

- Its correlation with the overlap change is r 0.99 over all swap layouts and 0.98 inside the two lower arms. For mean direction error these are 0.98 and 0.84.
- With the count in the fit, mean direction error adds nothing.
- Inside every start and arm, the Linear peak rises with the count: +0.4 to +1.3 points per 10 pairs. The slope on mean direction error, by contrast, ranges from -7.5 to +7.1 per 10 degrees and changes sign on the good start.

The 90-degree count was chosen after seeing these runs, so it needed its own test. That test is the held test below, and the count did not hold up there.

## Held test: reversed pairs or mean direction error?

A pair of map neighbours is *reversed* when its direction error is more than 90 degrees: in the layout the two districts sit on the wrong side of each other, so in the morph they have to pass through each other. The held test changes one measure while the other is held. The starts, seeds and checkpoints are the same as above.

| Arm | Each swap |
| --- | --- |
| Fewer reversed pairs | lowers the number of reversed pairs. Mean direction error stays within 0.25 degrees of the start. |
| More reversed pairs | raises the number of reversed pairs. Mean direction error stays within 0.25 degrees of the start. |
| Lower mean only | lowers mean direction error. No pair crosses 90 degrees in either direction, so the reversed pairs stay the same pairs. |
| Raise mean only | raises mean direction error. No pair crosses 90 degrees in either direction. |

For the first two arms, each swap is drawn from the 5 allowed swaps that change the count most, with ties broken by the smallest distance from the start's mean. For the last two arms, it is drawn from the 5 allowed swaps that change the mean most.

Most held runs run out of allowed swaps before 80. A run that stops between two checkpoints also keeps the layout where it stopped, and that layout is its last checkpoint. The counts of the first test are unchanged by this: `make_swaps.cjs` still writes the same 144 layouts for it.

The held arms reached these changes, as the mean over the three seeds at the last checkpoint:

| Start | Fewer reversed pairs | More reversed pairs | Lower mean only | Raise mean only |
| --- | --- | --- | --- | --- |
| good (23 reversed) | -20.7 pairs at 20 to 21 swaps | +50.3 pairs at 33 to 37 | -1.9 degrees at 52 to 62 | +9.7 degrees at 80 |
| medium (56) | -33.3 pairs at 28 to 29 | +69.7 pairs at 43 to 46 | -1.7 degrees at 47 to 49 | +9.1 degrees at 80 |
| bad (149) | -67.7 pairs at 45 to 47 | +74.0 pairs at 44 to 46 | -2.8 degrees at 65 to 73 | +8.4 degrees at 80 |

In the two count arms the mean moved by at most 0.25 degrees. In the two mean arms no pair crossed 90 degrees.

Predictions, written before the morph scores of the held test were seen. The rates come from the first test: 0.69 points of Linear peak per 10 reversed pairs, and 4.8 points per 10 degrees of mean direction error, each fitted alone over its 141 layouts.

- If reversed pairs drive the overlap:
  - fewer reversed pairs lowers the Linear peak by about 0.7 points per 10 pairs removed;
  - more reversed pairs raises it at about the same rate;
  - the two mean-only arms change it far less than 4.8 points per 10 degrees.
- If mean direction error drives the overlap: the other way round.

Fixed test:

- per start and arm, the change of the Linear peak and mean at the last checkpoint, against what each rate predicts from the measured changes;
- over all held-test layouts, one least-squares fit of the Linear peak change on both changes together. By design the two vary separately here.

### Held test results

See `results/held_test.html`. Change of the Linear overlap peak in percentage points, mean over the seeds, with the two predictions in brackets (from reversed pairs / from mean direction error):

| Start | Fewer reversed pairs | More reversed pairs | Lower mean only | Raise mean only |
| --- | --- | --- | --- | --- |
| good | +0.36 (-1.43 / +0.09) | +1.83 (+3.49 / +0.12) | +0.77 (0 / -0.88) | +6.02 (0 / +4.63) |
| medium | -0.19 (-2.31 / -0.11) | +1.61 (+4.83 / +0.12) | -0.01 (0 / -0.79) | +4.64 (0 / +4.34) |
| bad | -0.30 (-4.69 / -0.12) | +1.23 (+5.13 / +0.12) | -0.13 (0 / -1.32) | +2.79 (0 / +3.98) |

- **The reversed-pair count is not the cause.**
  - Removing 21 to 68 reversed pairs, with the mean held, left the overlap almost unchanged. The prediction was 1.4 to 4.7 points less.
  - Adding 50 to 74 raised it by 1.2 to 1.8 points, a quarter to a half of the prediction. Those swaps also separated 38 to 51 touching neighbour pairs.
- **Raising mean direction error causes overlap even when no pair is reversed.** Raising the mean by 8 to 10 degrees, with no pair crossing 90 degrees, raised the Linear peak by 2.8 to 6.0 points, close to the predicted 4.0 to 4.6.
- **Lowering mean direction error did not reduce the overlap here.** The prediction was 0.8 to 1.3 points less; the observed change was -0.1 to +0.8.
- **Mean direction error predicts better overall.**
  - The mean gap between predicted and observed, over the 12 start-and-arm cells, is 0.95 points for mean direction error and 2.62 for the reversed count.
  - Fitted together over the 134 held-test swap layouts, the Linear peak rises 4.1 points per 10 degrees of mean error and only 0.13 per 10 reversed pairs.
  - The Linear mean and both Forsch measures give the same picture.

Taken with the first test:

- Higher direction error does cause more overlap.
- Lower direction error reduces overlap only when the layout starts poor, as the bad start did in the first test.
- Over both tests together (275 swap layouts), the change of mean direction error alone fits 93% of the variance of the Linear peak change.

Added after these results (not tested): in both tests, the overlap also tends to rise when map neighbours stop touching. On the good start, the lower-mean arm lost 38 touching pairs while its mean went down, and its overlap went up. Adding the number of touching pairs to mean direction error raises the fit over both tests from 0.93 to 0.95. `../contact-test/` tests this.

## Limits

- Checkpoints of one run are not independent. The slopes describe these runs; they are not significance tests.
- Three starts on one fixed grid, one generator, three seeds per arm.
