# Can the layout metrics pick one best layout?

The open question is how to pick the one best hex map. The earlier weighted ranking score (`../weighted-ranking-original/`) rescales five layout metrics to 0-1 and takes their weighted mean. This folder asks what such a score can settle and what it cannot.

It uses only scores that the earlier experiments stored. No layout is generated or scored here.

This is exploratory. No prediction was written beforehand, and a first look at four metrics of the 126 district layouts came before the analysis.

## Layouts

| Set | Layouts | Grids | Stored in |
| --- | --- | --- | --- |
| District candidates on the NYU grid | 126 | 1 | `../fixed-grid-overlap/` |
| District layouts of the evaluation | 7 | 5 | `evidence/layout_metrics.csv` |
| County layouts, mainland | 11 | 9 | `../county-direction/` |
| Swap layouts, districts and counties | 381 | 4 | `../swap-test/`, `../county-direction/` |

The score's metrics are the five terms of the weighted ranking score, as `evidence/evaluate_layouts.py` measures them: Location, Neighbour pairs kept, Direction error, Roughness and States split. On one grid Roughness is the same for every layout and drops out, as it does in the score.

## What is computed

1. **Agreement.** Spearman correlation between every two headline layout metrics over the 126 layouts, and again inside each Noise level. Every metric is first turned so that higher means worse.
2. **Settings.** How much of each metric's variance lies between Noise levels, between Transform values and between seeds.
3. **Candidates.** The layouts that no other layout matches or beats on every metric and beats on one.
4. **Weights.** 20,000 weight sets, drawn evenly from all sets of nonnegative weights that add up to 1. For each one, the layout with the lowest weighted mean of the rescaled metrics wins.
5. **Pools.** The same weight sets with the 0-1 rescaling done over different pools of layouts.
6. **Morph scores.** The range of overlap, self-crossings and area change over layouts that share a grid.
7. **Different grids.** The same choice among the 7 district layouts and among the 11 county layouts.

## Steps

Run from the repository root. It takes a few seconds.

```sh
python experiments/layout-choice/analyze_choice.py
```

It needs the stored results of `fixed-grid-overlap/`, `swap-test/` and `county-direction/`, and `evidence/layout_metrics.csv`.

## Results

See `results/layout_choice.html`.

- **A poor layout is poor on everything.** Over the 126 layouts, all 45 pairs of the ten metrics that vary on one grid are positively related (Spearman +0.23 to +1.00, median +0.72). Noise accounts for 72% to 98% of the variance of each score metric and for 92% of the Linear overlap peak.
- **So keeping away from the poor layouts does not need the right weights.** For every one of the 20,000 weight sets, the winner comes from Noise 0.1 or lower and has a Linear overlap peak between 8.85% and 9.64%. The set runs from 8.85% to 17.28%, with a median of 9.73%.
- **Which of the good layouts wins does depend on the weights.**
  - 27 of the 126 layouts are candidates, and 15 different layouts win for some weights. The most frequent winner wins for 30% of the weight sets.
  - The winners are close together: 1.8 degrees of direction error, 44 neighbour pairs kept, 8 states split and 0.8 points of Linear overlap peak apart at most.
  - By overlap the winner ranks anywhere from 1st to 56th of 126.
- **Once Noise is fixed, most metrics are unrelated.** Of the 45 pairs, 17 still agree, 25 are unrelated and 3 trade mildly against each other. All three involve States split: against State borders kept (-0.28), Direction error (-0.26) and OrthoOrder-15 (-0.22).
- **Transform mostly moves States split.** At Noise 0 and 0.05, Transform 1 gives 8.8 states split on average against 12.2 to 16.3 at the other values, while direction error (30.1 to 30.7 degrees) and the Linear overlap peak (9.1% to 9.3%) stay about the same.
- **The 0-1 rescaling makes the winner depend on the pool.**
  - Adding the NYU map to the pool changes the winner for 44% of the weight sets, although the NYU map itself wins for only 1.2%.
  - Leaving out the Noise 0.4 layouts, none of which ever wins, changes the winner for 22%.
  - With equal weights the pick is the same layout in all five pools (`fixed-n0-t0p8`).
- **Of the three morph scores, only the overlap tells layouts on one grid apart.** The 405 layouts on the NYU grid all have a self-crossing peak of 36 districts with the Linear morph and 11 with the Forsch hybrid, and the same area change. The same holds for the county swap layouts on each of their three grids. Between grids, self-crossings differ by one or two regions and area change by a few percent.
- **Across grids the score and the overlap part ways.** This rests on 7 layouts, so it is a pointer and not a result.
  - Among the district layouts of `evidence/`, the two generator layouts on their own grids win for 91% of the weight sets. They have the highest overlap of the six layouts other than the NYU map (9.81% and 10.00% Linear, 14.60% Forsch).
  - The layout with the lowest overlap (`fixed-n0-t0p6`, 9.15%) wins for no weight set.
  - Direction error does not order these six layouts by overlap (Spearman +0.09).
  - Among the county layouts, the generator at its defaults wins for 68% of the weight sets and the state-walls layout for 32%. The lowest overlap (8.63%) is 0.3 points below the generator default.

## What this leaves open

- Whether a difference of 0.8 points of overlap between candidates can be seen in the morph. If not, the candidates are tied on the morph and the choice is one of preference.
- What the grid adds. On one grid the assignment decides the overlap; between grids the layout metrics no longer follow it. Done since: `../grid-test/` traces the gap between the NYU grid and the generator's grids to the size at which the hexagons are drawn (0.958 of full size against full size).
- A scale for the score's terms that does not depend on the pool. Done since: `../weighted-ranking/` now divides every term by a reference value of the map (`scale-check.cjs` there compares the two rules).

## What is stored

| In the repository | Purpose |
| --- | --- |
| `analyze_choice.py` | The analysis. Its plotting helpers come from `../fixed-grid-overlap/analyze.py`. |
| `results/layout_choice.html` | The report. |
| `results/metric_agreement.csv` | The correlations of step 1. |
| `results/fixed_grid_layouts.csv` | The 126 layouts: metrics, overlap, whether a candidate, share of weight sets won. |
| `results/pools.csv` | The pools of step 5. |
| `results/morph_scores_by_grid.csv` | The ranges of step 6. |
| `results/analyze_choice_output.txt` | What the analysis prints. |

## Limits

- All 126 candidates share one grid and one generator. The two sets with different grids have 7 and 11 layouts.
- The morph overlap is the only outcome. Nothing here says which layout reads best as a map.
- The weight sets are drawn evenly; a user's weights need not be.
- Grids are told apart by their number of hex pairs and their area change.
