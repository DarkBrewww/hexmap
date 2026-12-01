# Contact test: neighbour contact against direction error

`../swap-test/` showed that raising direction error raises the morph overlap. In those swaps, losing neighbour contact came with it: over the 275 swap layouts the two changes are correlated at -0.88, and the change in the number of touching neighbour pairs fits the overlap change almost as well as direction error does. This test separates the two.

A pair of map neighbours is **in contact** when its two cells touch. `pairs_kept` of `evidence/evaluate_layouts.py` counts these pairs.

## Design

The same three starts on the Fixed NYU grid as in `../swap-test/`, and the same kind of step: two districts whose cells touch swap cells. Seeds 1, 2 and 3 for each arm, scored after 10, 20, 40 and 80 swaps. A run that has no allowed swap left also keeps the layout where it stopped.

| Arm | Each swap | What is held |
| --- | --- | --- |
| Fewer contacts | drawn from the 5 allowed swaps that lower the number of pairs in contact most | mean direction error stays within 0.25 degrees of the start |
| More contacts | the same, raising the number | the same |
| Raise direction error | drawn from the 5 allowed swaps that raise mean direction error most | no swap changes the number of pairs in contact |
| Lower direction error | the same, lowering it | the same |

What the swaps did, before any morph score was seen (last layout of each run, mean of the three seeds):

| Start | Direction error, pairs in contact | Fewer contacts | More contacts | Raise direction error | Lower direction error |
| --- | --- | --- | --- | --- | --- |
| good | 30.2 degrees, 616 | -216 pairs, +0.2 degrees | +43 pairs, +0.2 degrees, stops after 30 to 33 swaps | +11.7 degrees, 0 pairs | -0.7 degrees, 0 pairs, stops after 19 swaps |
| medium | 35.0 degrees, 564 | -221 pairs, +0.2 degrees | +76 pairs, +0.2 degrees, stops after 54 swaps | +12.2 degrees, 0 pairs | -2.5 degrees, 0 pairs, stops after 53 to 54 swaps |
| bad | 44.9 degrees, 496 | -232 pairs, +0.2 degrees | +121 pairs, +0.1 degrees | +12.7 degrees, 0 pairs | -5.2 degrees, 0 pairs |

So each of the two measures moves a long way while the other stays put. In the raise arm the count of pairs in contact is the same, but they need not be the same pairs.

## Predictions

Written before the morph scores of these layouts were seen.

The basis is a least-squares fit over the 275 layouts of `../swap-test/` (both tests), of the change of the Linear overlap peak on the change of each measure:

| Fit | Per degree of direction error | Per pair in contact lost |
| --- | --- | --- |
| Direction error alone | +0.47 points | |
| Pairs in contact alone | | +0.060 points |
| Both together | +0.35 points | +0.019 points |

That fit cannot tell the three apart, because the two changes went together there. Here they do not, so each reading predicts something different:

| Reading | Fewer contacts (about -220 pairs) | Raise direction error (about +12 degrees) |
| --- | --- | --- |
| Only direction error matters | about 0 | about +5.7 points |
| Only contact matters | about +13 points | about 0 |
| Both matter, as in the joint fit | about +4.2 points | about +4.2 points |

1. **Raise direction error:** the Linear peak is higher than at the start, from each of the three starts, at the last checkpoint. Direction error is a cause without any loss of contact.
2. **Fewer contacts:** the Linear peak is higher than at the start, from each start. Losing contact is a cause of its own.
3. **Sizes:** each is within half and twice the joint fit. Over the raise arm, 0.17 to 0.69 points per degree. Over the fewer-contacts arm, 0.009 to 0.038 points per pair lost.
4. **The helping arms:** in the earlier tests, lowering direction error helped only the layout that started poor. So from the bad start, lowering direction error (-5.2 degrees) lowers the Linear peak, and so does adding contacts (+121 pairs). From the good start neither changes it by more than 0.5 points.
5. **Together:** in a fit over all layouts of this test, the overlap change rises with the direction-error change and with the number of pairs that lost contact.

What would count against contact as a cause of its own: the fewer-contacts arm raising the Linear peak by less than 1 point for about 220 pairs lost.

## Steps

Run from the repository root. Needs the same setup as `../fixed-grid-overlap/` (`npm install`; set `HEXMAP_CHROMIUM` to a local Chrome to skip Playwright's browser download).

```sh
node experiments/contact-test/make_contact_swaps.cjs
node evidence/morph_scores.cjs experiments/contact-test/contacts.json experiments/contact-test/contacts_morph.csv
python evidence/evaluate_layouts.py experiments/contact-test/contacts.json --morph experiments/contact-test/contacts_morph.csv --out experiments/contact-test/contacts-metrics
python experiments/contact-test/analyze_contacts.py
```

`make_contact_swaps.cjs` writes `contacts.json` (138 layouts the morph viewer can import) and `contacts_manifest.csv`. The swaps are seeded, so every run writes the same layouts.

## Results

See `results/contact_test.html`. All five predictions held.

| Prediction | Observed |
| --- | --- |
| 1. Raise direction error: Linear peak higher from each start | +5.6, +5.6 and +6.3 points for +11.7 to +12.7 degrees |
| 2. Fewer contacts: Linear peak higher from each start | +4.6, +2.9 and +1.3 points for 216 to 232 pairs lost |
| 3. Sizes within half and twice the joint fit | 0.49 points per degree over the raise arm, 0.012 per pair lost over the fewer-contacts arm |
| 4. Helping arms help the bad start and leave the good start alone | bad start: -1.1 (lower direction error) and -2.3 (more contacts); good start: -0.1 and +0.4 |
| 5. Together: both coefficients positive | +0.45 per degree and +0.011 per pair lost, R squared 0.91 |

- **Direction error is a cause without any loss of contact.** With the number of pairs in contact unchanged, 12 more degrees raise the Linear peak by 5.6 to 6.3 points from every start. That is 0.49 points per degree, the rate of the first swap test (0.47), where contacts were lost along the way.
- **Losing contact is a cause of its own, and the smaller one.** With direction error held, losing 216 to 232 pairs (35% to 47% of the pairs in contact) raises the Linear peak by 4.6 points from the good start, 2.9 from the medium and 1.3 from the bad.
- **A lost contact costs more in a good layout.** Per pair lost: 0.021 points from the good start, 0.013 from the medium, 0.006 from the bad.
- **The earlier joint fit gave contact too much.** It put 0.35 points on a degree and 0.019 on a pair. Measured apart here: 0.45 to 0.49 and 0.011 to 0.012.
- **Helping is harder than harming, as before.**
  - Lowering direction error with the contacts held lowers the Linear peak by 1.1 points from the bad start (-5.2 degrees), 0.6 from the medium (-2.5 degrees) and 0.1 from the good (-0.7 degrees). That is about 0.2 points per degree, less than half of what a degree costs on the way up.
  - Adding contacts lowers it by 2.3 points from the bad start (+121 pairs) and not at all from the medium and the good.
- **The two together account for the gap between the starts.** The bad start has 14.7 degrees more direction error and 120 fewer pairs in contact than the good one. At 0.47 points per degree and 0.012 per pair that is 6.9 + 1.4 = 8.3 points; the Linear peaks are 8.4 points apart.
- The Forsch hybrid shows the same picture: +5.2 to +5.8 points in the raise arm, and +3.5, +2.8 and +0.6 in the fewer-contacts arm.

## What is stored

| In the repository | Purpose |
| --- | --- |
| `make_contact_swaps.cjs`, `analyze_contacts.py` | The scripts for the steps above. The generator is built on `../swap-test/make_swaps.cjs`, and the analysis uses the plotting code of `../swap-test/analyze_swaps.py`. |
| `contacts_manifest.csv` | Every layout with its start, arm, seed, number of swaps, direction error and pairs in contact. |
| `contacts_morph.csv` | The morph page's 101 frames per layout and method. |
| `contacts-metrics/layout_metrics.csv` | One row per layout with every layout metric. |
| `results/` | The report and the tables behind it. `analyze_contacts_output.txt` is what the analysis prints. |

`contacts.json` and the other outputs of `evaluate_layouts.py` are large and are written again by the steps above, so they are not stored.

## Limits

- Three starts and three seeds per arm; checkpoints of one run are not independent.
- The direction arms keep the number of pairs in contact, not the pairs themselves.
- The helping arms stop early from the better starts, so they move their measure less than the other arms do.
- One grid, the NYU cells.
