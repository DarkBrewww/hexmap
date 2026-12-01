# Experiments

Each folder holds the scripts, the saved results and a README with the commands to run them again. Run the commands from the repository root.

| Folder | Question | Main result page |
| --- | --- | --- |
| `fixed-grid-overlap/` | On one fixed grid, which layout metrics go with morph overlap? Includes the path-crossing and neighbour-shear tests. | `fixed-grid-overlap/results/report.html`, `path_crossings.html`, `shear_test.html` |
| `staged-timing/` | Does the Linear morph overlap less when a district's travel and its change of outline are separated in time? | `staged-timing/results/staged_timing.html` |
| `weighted-ranking/` | A copy of `hex-layouts/` with a five-term ranking score on a fixed scale, so a layout's score does not depend on the other layouts. The one to use for ranking. | Open the page; see its README |
| `weighted-ranking-original/` | The same page with the earlier score, which rescales each term from 0 to 1 within the batch, so the ranking depends on which layouts are in the batch. Kept to reproduce earlier rankings and to compare the two rules. | Open the page; see its README |
| `swap-test/` | Does direction error cause morph overlap? Districts in touching cells swap cells to raise or lower it, and a second test holds one measure while another changes. | `swap-test/results/swap_test.html`, `held_test.html` |
| `county-direction/` | Does the swap-test result carry over to the mainland counties? County layouts at several generator settings, and swaps from the three county layouts of `evidence/`. | `county-direction/results/county_direction.html` |
| `contact-test/` | Is losing neighbour contact a cause of morph overlap of its own? Swaps that change the contacts with direction error held, and the other way round. | `contact-test/results/contact_test.html` |
| `grid-test/` | Does the grid itself change the overlap? The same assignment on a shifted, resized or differently drawn grid, and the generator's grid settings. | `grid-test/results/grid_test.html` |
| `layout-choice/` | Can the layout metrics pick one best layout? An analysis of stored scores: which metrics agree, how many candidates remain, how much the weights decide. | `layout-choice/results/layout_choice.html` |
| `selection-test/` | Do the ranking rules pick low-overlap layouts among layouts they have not seen? Four rules, with their picks recorded before scoring. | `selection-test/results/selection_test.html` |

The scores come from `evidence/morph_scores.cjs` and `evidence/evaluate_layouts.py`; `county-direction/` reads the county morph page instead. `layout-choice/` and the two ranking folders score nothing new.

The stored results let every analysis run on its own. To rebuild from scratch, keep this order:

- `fixed-grid-overlap/` before `staged-timing/`, which builds on its candidates.
- `swap-test/` before `county-direction/`, `contact-test/`, `grid-test/` and `selection-test/`. It rebuilds its three starting layouts itself. Its analysis reuses the plotting code of `fixed-grid-overlap/analyze.py`, and the four later analyses reuse the plotting code of `swap-test/analyze_swaps.py`.
- `contact-test/` before `grid-test/`, whose last table uses its rates.
- `layout-choice/` after `fixed-grid-overlap/`, `swap-test/` and `county-direction/`, whose stored scores it reads.
