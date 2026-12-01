# Grid test: does the grid itself change the morph overlap?

The swap tests change which district sits in which cell of one grid. Across grids the picture was less clear: among the district layouts of `evidence/`, the two on the generator's own grids have more overlap than the layouts on the NYU grid at about the same direction error (`../layout-choice/`). This test asks what a grid adds, apart from the assignment.

## Part A: the same assignment on a changed grid

Two starts: the generator at its defaults on its own grid (`gen-default`) and Noise 0, Transform 1 on the NYU cells (`nyu-n0-t1`). Every district keeps its cell. Only the grid changes:

| Variant | Change | Direction error | Pairs in contact |
| --- | --- | --- | --- |
| `same` | nothing (for the NYU start: the same cells, written as a generated layout) | same | same |
| `shift-x2`, `shift-y2` | the whole grid moves two hex steps right, or down | same | same |
| `scale-0p8`, `scale-1p25` | the whole grid shrinks or grows around its centre, hexagons included | same | same |
| `radius-0p6`, `radius-0p8`, `radius-1` | the hexagons are drawn at this share of their full size; the spacing stays | same | same |

The generator draws hexagons at full size. The NYU grid draws them at 0.958 of full size, so `radius-1` exists only for the NYU start.

Direction error is `dir_mean` of `evidence/evaluate_layouts.py`, 30.3 degrees for `gen-default` and 30.2 for `nyu-n0-t1`.

Two more variants, which turned the whole grid by 30 and by 60 degrees, were scored with these and are not part of this folder.

## Part B: the generator's grid settings

Noise 0, so nothing is random, with every combination of Shape (flat-side, flat-base), Shift (none, x, y, xy), Smooth (10, 20, 40) and Transform (0, 0.5, 1). Each is a grid and the assignment the generator finds on it. 64 of the 72 combinations give a layout; Smooth 40 with Transform 1 is rejected for a self-crossing boundary in all eight cases.

Before any morph score was seen: direction error runs from 29.6 to 32.2 degrees over the 64 layouts and the pairs in contact from 593 to 627. The six Noise 0 layouts on the NYU grid (`../fixed-grid-overlap/`) run from 29.7 to 30.5 degrees, with a Linear overlap peak of 8.92% to 9.25%.

## Predictions

Written before the morph scores of these layouts were seen.

In the Linear morph every outline point moves on a straight line at constant speed. Two consequences follow from that alone:

- A shift adds the same motion to every district, so at every frame the picture is the same picture, moved.
- A scaling of the whole grid gives, at every frame, a picture that the unscaled morph also shows, at another time and another size.

The overlap is a share of the drawn area, so neither should change its peak.

1. **Shift:** the Linear overlap peak and mean stay within 0.1 points of `same`, for both starts.
2. **Scale:** the Linear overlap peak stays within 0.1 points of `same`. The mean over frames may move, because the same pictures come at other times.
3. **Hexagon size:** smaller hexagons give a lower Linear peak. `radius-0p6` is below the full-size layout of the same start.
4. **Spread across grids (Part B):** the Linear peak differs by at least 1 point between the lowest and the highest of the 64 layouts.
5. **Direction error across grids (Part B):** it explains little of that spread. Its Spearman correlation with the Linear peak over the 64 layouts is below +0.5. On one grid across Noise levels it was +0.92; among the six layouts of `evidence/` on five grids it was +0.09.
6. **Generated grids against the NYU grid (Part B):** more than half of the 64 layouts have a higher Linear peak than 9.25%, the highest of the six Noise 0 layouts on the NYU grid.

No prediction is made for which setting matters most, for the Forsch hybrid under scaling, or for the direction of the hexagon-size effect on the Forsch hybrid. Those are described, not tested.

## Steps

Run from the repository root. Needs the same setup as `../fixed-grid-overlap/` (`npm install`; set `HEXMAP_CHROMIUM` to a local Chrome to skip Playwright's browser download).

```sh
node experiments/grid-test/make_grid_layouts.cjs
node evidence/morph_scores.cjs experiments/grid-test/grids.json experiments/grid-test/grids_morph.csv
python evidence/evaluate_layouts.py experiments/grid-test/grids.json --morph experiments/grid-test/grids_morph.csv --out experiments/grid-test/grids-metrics
python experiments/grid-test/analyze_grids.py
```

`make_grid_layouts.cjs` writes `grids.json` (79 layouts the morph viewer can import) and `grids_manifest.csv`.

The analysis also reads `../contact-test/results/contact_results.csv` for its last table, so run that test first.

## Results

See `results/grid_test.html`. All six predictions held.

| Prediction | Observed |
| --- | --- |
| 1. Shift: Linear peak and mean within 0.1 points | largest change 0.02 points |
| 2. Scale: Linear peak within 0.1 points | largest change 0.05 points (the mean moves by up to 0.12) |
| 3. Smaller hexagons, lower Linear peak | at 0.6 of full size 4.3% against 10.4% (generator start) and 3.8% against 10.2% (NYU start) |
| 4. At least 1 point between the grids of Part B | 9.05% to 11.49%, 2.4 points |
| 5. Direction error explains little of it | Spearman +0.09 |
| 6. More than half of the generated grids above the NYU grid | 63 of 64 above 9.25% |

- **Where the grid sits and how large it is do not change the Linear overlap.** Moving it two hex steps or resizing it to 0.8 or 1.25 leaves the Linear peak within 0.05 points. The Forsch hybrid is also unchanged by a move, but not by a resize: 1.1 to 1.2 points lower at 0.8 and 1.4 higher at 1.25.
- **How large the hexagons are drawn changes it a great deal.** Same cells, same spacing:

  | Hexagons drawn at | Linear peak, generator start | Linear peak, NYU start | Forsch peak, generator start | Forsch peak, NYU start |
  | --- | --- | --- | --- | --- |
  | 0.6 of full size | 4.3% | 3.8% | 4.2% | 4.0% |
  | 0.8 | 6.4% | 5.9% | 7.6% | 7.5% |
  | 0.958 (the NYU grid's own) | | 8.9% | | 12.5% |
  | full size | 10.4% | 10.2% | 14.2% | 14.6% |

- **That is the gap between the NYU grid and the generator's grids.**
  - The NYU grid draws its hexagons at 0.958 of full size, and so do the two Meulemans layouts of `evidence/`. The generator draws them at full size.
  - On the NYU start those 4% are worth 1.25 points of Linear peak and 2.05 of Forsch peak.
  - Drawn at full size the NYU start has 10.17%, next to 10.41% for the generator start and 10.15% for the mean of the 64 generated grids.
  - So overlap scores of layouts drawn at different hexagon sizes cannot be compared as they are. In `evidence/layout_metrics.csv` the two generator layouts carry about 1.25 points of Linear peak that the other five layouts do not.
  - The county layouts are all drawn at full size (`evidence/build_county_morph_data.py`), so the county comparison is not affected.
- **Between the generator's own grids the Linear peak differs by 2.4 points, and the layout metrics do not say why.**
  - Direction error runs from 29.6 to 32.2 degrees and does not order the layouts (Spearman +0.09). Neither do the pairs in contact (+0.02). No property reaches 0.3 in either direction.
  - No setting accounts for much of it: Shape 5% of the variance, Transform 10%, Smooth 11%, Shift 5%.
  - For scale: the 36 layouts at Noise 0 and 0.05 on the one NYU grid differ by 0.95 points (8.85% to 9.80%).
- **For the Forsch hybrid the cell shape matters.** Shape accounts for 72% of the variance of the Forsch peak: flat-side grids average 14.5% and flat-base grids 15.8%. For the Linear morph the two are 10.2% and 10.1%.
- **Described, not predicted:** starting from the NYU start at full size and using the rates of `../contact-test/`, the direction error and contacts of the generated layouts would give a Linear peak of 10.5% on average. They have 10.15%, between 1.3 points below and 0.7 above what those two measures give.

## What is stored

| In the repository | Purpose |
| --- | --- |
| `make_grid_layouts.cjs`, `analyze_grids.py` | The scripts for the steps above. The analysis uses the plotting code of `../swap-test/analyze_swaps.py`. |
| `grids_manifest.csv` | Every layout with its part, variant or settings, hex step, drawn hexagon size, direction error and pairs in contact. |
| `grids_morph.csv` | The morph page's 101 frames per layout and method. |
| `grids-metrics/layout_metrics.csv` | One row per layout with every layout metric. |
| `results/` | The report and the tables behind it. `analyze_grids_output.txt` is what the analysis prints. |

`grids.json` and the other outputs of `evaluate_layouts.py` are written again by the steps above, so they are not stored.

## Limits

- Part A has two starts and one layout per variant.
- Part B is Noise 0 only, and Smooth 40 with Transform 1 gave no layout.
- In Part B the grid and the assignment change together.
- The overlap is a raster estimate, so changes of a few hundredths of a point are within its precision.
- Why two grids with the same direction error and contacts differ by a point or more is not answered here.
