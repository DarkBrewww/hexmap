#!/usr/bin/env python3
# Selection test analysis: do the layouts each ranking rule picked have little morph overlap?
# README.md gives the rules, the yardstick and the predictions, all fixed before the scores were seen.
#
#   python experiments/selection-test/analyze_selection.py
#
# Needs picks.csv and layouts_manifest.csv (make_pools.cjs) and fixed_morph.csv and generated_morph.csv
# (evidence/morph_scores.cjs). Writes results/selection_results.csv, results/pool_layouts.csv and
# results/selection_test.html.
import csv, html, importlib.util, itertools, os, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("analyze_swaps", os.path.join(os.path.dirname(HERE), "swap-test", "analyze_swaps.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
A = S.A
OUT = os.path.join(HERE, "results")
E = html.escape
POOLS = ["fixed-mixed", "fixed-good", "generated-mixed", "generated-good"]
POOL_LABEL = {"fixed-mixed": "Fixed NYU grid, all layouts", "fixed-good": "Fixed NYU grid, Noise 0.05",
              "generated-mixed": "Generated grid, all layouts", "generated-good": "Generated grid, Noise 0.05"}
SCORES = [("linear_peak", "Linear overlap peak"), ("forsch_peak", "Forsch overlap peak")]
STYLE = S.EXTRA_STYLE + """
td.yes { color: var(--series-3); font-weight: 600; } td.no { color: var(--series-2); font-weight: 600; }
td.left, th.left { text-align: left; } h3 { font-size: 15px; margin: 20px 0 6px; } table.rules td:first-child { white-space: nowrap; }
svg .ctx { fill: var(--axis); stroke: none; } svg .ref { fill: var(--surface-1); stroke: var(--series-1); stroke-width: 2; }
.legend span.ctx { --c: var(--axis); } .figs.two figure { max-width: 480px; }
"""


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def chance(n, picks=3, level=0.05):
    # The sums of the ranks of three layouts drawn at random from n, and the largest sum that at most 5% of draws reach.
    counts = defaultdict(int)
    for combo in itertools.combinations(range(1, n + 1), picks):
        counts[sum(combo)] += 1
    total = sum(counts.values())
    cumulative, threshold = 0, 0
    for s in sorted(counts):
        if (cumulative + counts[s]) / total > level:
            break
        cumulative += counts[s]
        threshold = s
    share = lambda value: sum(c for s, c in counts.items() if s <= value) / total     # ranks may be halves when layouts tie
    return threshold, share


def strip(rules, values, title, xlabel):
    # One row per rule on a shared overlap axis: every layout of the pool as a small grey dot, the three picks on top.
    W, L, R, T, rowh = 480, 196, 14, 28, 24
    H = T + rowh * len(rules) + 38
    ticks = A.nice_ticks(min(values.values()), max(values.values()), 5)
    x0, x1 = ticks[0], ticks[-1]
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, E(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (4, E(title)))
    for t in ticks:
        s.append('<line class="grid" x1="%g" x2="%g" y1="%d" y2="%d"/>' % (sx(t), sx(t), T - 4, H - 34))
        s.append('<text x="%g" y="%d" text-anchor="middle">%s</text>' % (sx(t), H - 20, A.fmt(t)))
    s.append('<text x="%g" y="%d" text-anchor="middle">%s</text>' % ((L + W - R) / 2, H - 4, E(xlabel)))
    for i, (label, picks, reference) in enumerate(rules):
        y = T + rowh * i + rowh / 2
        s.append('<text x="%d" y="%g" text-anchor="end">%s</text>' % (L - 8, y + 4, E(label)))
        for v in values.values():
            s.append('<circle class="ctx" cx="%g" cy="%g" r="2"/>' % (sx(v), y))
        for name in picks:
            tip = "%s\n%s\n%s: %.2f%%" % (label, name, xlabel, values[name])
            s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="8"/><circle class="%s" cx="%g" cy="%g" r="4.5"/></g>'
                     % (E(tip), sx(values[name]), y, "ref" if reference else "s1", sx(values[name]), y))
    s.append("</svg>")
    return "".join(s)


def main():
    os.makedirs(OUT, exist_ok=True)
    morph = {}
    for name in ("fixed_morph.csv", "generated_morph.csv"):
        morph.update(S.load_morph(os.path.join(HERE, name)))
    manifest = read(os.path.join(HERE, "layouts_manifest.csv"))
    pools = {p: [r["id"] for r in manifest if p in r["pools"].split()] for p in POOLS}
    noise = {r["id"]: r["noise"] for r in manifest}
    rank, value = {}, {}
    for p in POOLS:
        for k, _ in SCORES:
            values = [morph[i][k] for i in pools[p]]
            value[(p, k)] = dict(zip(pools[p], values))
            rank[(p, k)] = dict(zip(pools[p], A.ranks(values)))
    with open(os.path.join(OUT, "pool_layouts.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "layout", "noise", "linear_peak", "linear_peak_rank", "forsch_peak", "forsch_peak_rank"])
        for p in POOLS:
            for i in sorted(pools[p], key=lambda i: value[(p, "linear_peak")][i]):
                w.writerow([p, i, noise[i], "%.3f" % value[(p, "linear_peak")][i], "%g" % rank[(p, "linear_peak")][i],
                            "%.3f" % value[(p, "forsch_peak")][i], "%g" % rank[(p, "forsch_peak")][i]])

    groups = defaultdict(list)
    for r in read(os.path.join(HERE, "picks.csv")):
        groups[(r["pool"], r["scale"], r["weights"], r["candidate"] == "1")].append(r)
    results = []
    for (p, scale, weights, candidate), rs in groups.items():
        rs.sort(key=lambda r: int(r["rank"]))
        picks = [r["layout"] for r in rs]
        extra = [r["with_extras_layout"] for r in rs]
        threshold, share = chance(len(pools[p]))
        row = {"pool": p, "scale": scale, "weights": weights, "candidate": candidate, "picks": picks, "with_extras": extra,
               "changed": picks != extra, "threshold": threshold, "n": len(pools[p])}
        for k, _ in SCORES:
            ranks = [rank[(p, k)][i] for i in picks]
            row[k] = [value[(p, k)][i] for i in picks]
            row[k + "_ranks"] = ranks
            row[k + "_sum"] = sum(ranks)
            row[k + "_share"] = share(sum(ranks))
            row[k + "_beats"] = sum(ranks) <= threshold
            row[k + "_mean"] = statistics.fmean(row[k])
            # The same for the three layouts ranked first once the extra layouts are in the pool, where they are pool members.
            inside = [i for i in extra if i in rank[(p, k)]]
            row[k + "_extra_sum"] = sum(rank[(p, k)][i] for i in inside) if len(inside) == len(extra) else None
        results.append(row)
    label = lambda r: ("%s, %s" % (r["scale"], r["weights"])) if r["candidate"] else "Reference: Orientation alone"
    with open(os.path.join(OUT, "selection_results.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "layouts", "scale", "weights", "candidate", "picks", "linear_peaks", "linear_ranks", "linear_rank_sum", "rank_sum_that_beats_chance",
                    "share_of_random_draws_as_good", "beats_chance", "linear_peak_mean_of_picks", "pool_lowest", "pool_median", "pool_highest",
                    "forsch_rank_sum", "forsch_beats_chance", "picks_with_extra_layouts", "changed_by_extra_layouts"])
        for r in results:
            v = list(value[(r["pool"], "linear_peak")].values())
            w.writerow([r["pool"], r["n"], r["scale"], r["weights"], int(r["candidate"]), " ".join(r["picks"]), " ".join("%.2f" % x for x in r["linear_peak"]),
                        " ".join("%g" % x for x in r["linear_peak_ranks"]), "%g" % r["linear_peak_sum"], r["threshold"], "%.4f" % r["linear_peak_share"],
                        int(r["linear_peak_beats"]), "%.3f" % r["linear_peak_mean"], "%.3f" % min(v), "%.3f" % statistics.median(v), "%.3f" % max(v),
                        "%g" % r["forsch_peak_sum"], int(r["forsch_peak_beats"]), " ".join(r["with_extras"]), int(r["changed"])])

    # ---- the predictions
    K = "linear_peak"
    candidates = [r for r in results if r["candidate"]]
    get = lambda p, scale, weights: next(r for r in candidates if r["pool"] == p and r["scale"] == scale and r["weights"] == weights)
    mixed = [r for r in candidates if r["pool"].endswith("mixed")]
    good = [r for r in candidates if r["pool"].endswith("good")]
    checks = []
    checks.append(("1. Mixed pools: all four candidates beat chance on both grids", all(r[K + "_beats"] for r in mixed),
                   "%d of %d cases beat chance; rank sums %s" % (sum(r[K + "_beats"] for r in mixed), len(mixed), ", ".join("%g" % r[K + "_sum"] for r in mixed))))
    checks.append(("2. Good pools: at most one of the eight cases beats chance", sum(r[K + "_beats"] for r in good) <= 1,
                   "%d of %d cases beat chance; rank sums %s" % (sum(r[K + "_beats"] for r in good), len(good), ", ".join("%g" % r[K + "_sum"] for r in good))))
    pairs = [(get(p, "fixed scale", "Orientation 3")[K + "_mean"], get(p, "fixed scale", "equal weights")[K + "_mean"]) for p in POOLS]
    checks.append(("3. Fixed scale: the picks of Orientation 3 have a mean Linear peak no higher than those of equal weights, in each pool",
                   all(a <= b + 1e-9 for a, b in pairs), "; ".join("%s: %.2f%% against %.2f%%" % (p, a, b) for p, (a, b) in zip(POOLS, pairs))))

    # ---------------------------------------------------------------- page
    P = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
         "<title>Selection test</title><style>%s</style></head><body><div class='viz-root'>" % (A.STYLE + STYLE)]
    P.append("<h1>Selection test: do the ranking rules pick low-overlap layouts?</h1><p>Four rules ranked %d layouts that no earlier test had seen, "
             "in four pools, before any of them had a morph score. This page checks their first three picks against the Linear overlap peak.</p>"
             % len({i for p in POOLS for i in pools[p]}))
    P.append("<h2>The predictions</h2><p>Written in README.md before the morph scores were seen. A rule beats chance in a pool when the ranks of its "
             "three picks add up to a sum that three random layouts reach in at most 5% of draws.</p>"
             "<table><tr><th>Prediction</th><th>Held</th><th class='left'>Observed</th></tr>")
    for text, ok, seen in checks:
        P.append("<tr><td>%s</td><td class='%s'>%s</td><td class='left'>%s</td></tr>" % (E(text), "yes" if ok else "no", "yes" if ok else "no", E(seen)))
    P.append("</table>")

    P.append("<h2>Where the picks fall</h2><p>Each row is one rule. The small grey dots are all layouts of the pool; the large dots are the three "
             "layouts the rule ranked first. Left is better. Hover for the layout.</p><div class='legend'><span style='--c: var(--series-1)'>"
             "The three picks of a candidate rule</span><span class='hollow' style='--c: var(--series-1)'>The three picks of the reference</span>"
             "<span class='ctx'>Every layout of the pool</span></div><div class='figs two'>")
    for p in POOLS:
        rules = [(label(r).replace("Reference: ", ""), r["picks"], not r["candidate"]) for r in results if r["pool"] == p]
        P.append("<figure>%s</figure>" % strip(rules, value[(p, K)], "%s (%d layouts)" % (POOL_LABEL[p], len(pools[p])), "Linear overlap, peak (%)"))
    P.append("</div>")

    P.append("<h2>Every rule in every pool</h2><p>Ranks are by Linear overlap peak inside the pool, 1 for the lowest. The share is how often three "
             "random layouts do as well or better.</p>")
    for p in POOLS:
        v = list(value[(p, K)].values())
        threshold = next(r["threshold"] for r in results if r["pool"] == p)
        P.append("<h3>%s</h3><p>%d layouts, Linear peak %.2f%% to %.2f%% (median %.2f%%). A rank sum of %d or less beats chance.</p>"
                 "<table class='rules'><tr><th>Rule</th><th>Linear peak of the three picks (%%)</th><th>Their ranks</th><th>Rank sum</th><th>Random draws as good</th>"
                 "<th>Beats chance</th><th>Mean of the picks (%%)</th><th>Forsch rank sum</th><th>Beats chance, Forsch</th></tr>"
                 % (E(POOL_LABEL[p]), len(v), min(v), max(v), statistics.median(v), threshold))
        for r in results:
            if r["pool"] != p:
                continue
            P.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%g</td><td>%.1f%%</td><td class='%s'>%s</td><td>%.2f</td><td>%g</td><td class='%s'>%s</td></tr>" % (
                E(label(r)), ", ".join("%.2f" % x for x in r[K]), ", ".join("%g" % x for x in r[K + "_ranks"]), r[K + "_sum"], 100 * r[K + "_share"],
                "yes" if r[K + "_beats"] else "no", "yes" if r[K + "_beats"] else "no", r[K + "_mean"], r["forsch_peak_sum"],
                "yes" if r["forsch_peak_beats"] else "no", "yes" if r["forsch_peak_beats"] else "no"))
        P.append("</table>")

    P.append("<h2>The pool check</h2><p>Three layouts were added to each pool that should not matter: the original NYU map and two layouts at "
             "Noise 0.8. None of them is ever among the first three. This part was known before the morph scores; the rank sums are new.</p>"
             "<table><tr><th>Pool</th><th>Rule</th><th>First three changed</th><th>Rank sum before</th><th>Rank sum after</th></tr>")
    for r in candidates:
        P.append("<tr><td>%s</td><td>%s</td><td class='%s'>%s</td><td>%g</td><td>%s</td></tr>" % (
            E(POOL_LABEL[r["pool"]]), E(label(r)), "no" if r["changed"] else "yes", "yes" if r["changed"] else "no", r[K + "_sum"],
            "%g" % r[K + "_extra_sum"] if r[K + "_extra_sum"] is not None else ""))
    changed = defaultdict(int)
    for r in candidates:
        changed[r["scale"]] += r["changed"]
    P.append("</table><p>%s.</p>" % "; ".join("%s: changed in %d of %d cases" % (E(scale.capitalize()), n, sum(1 for r in candidates if r["scale"] == scale))
                                              for scale, n in changed.items()))
    totals = defaultdict(lambda: [0, 0, 0.0])
    for r in candidates:
        t = totals[(r["scale"], r["weights"])]
        t[0] += r[K + "_beats"]; t[1] += 1; t[2] += r[K + "_share"]
    P.append("<h2>Described, not predicted: the four candidates side by side</h2><table><tr><th>Rule</th><th>Pools where it beats chance</th>"
             "<th>Mean share of random draws as good</th></tr>")
    for (scale, weights), t in totals.items():
        P.append("<tr><td>%s, %s</td><td>%d of %d</td><td>%.1f%%</td></tr>" % (E(scale), E(weights), t[0], t[1], 100 * t[2] / t[1]))
    P.append("</table>")
    P.append("<h2>Limits</h2><ul><li>Four pools and three picks per rule: a rule can beat chance in a pool by luck about once in twenty.</li>"
             "<li>One generator and one map. The good pools have 20 and 19 layouts.</li>"
             "<li>The Linear overlap peak is the yardstick; nothing here says which layout reads best as a map.</li>"
             "<li>Layouts of the two grids are never compared with each other, because their hexagons are drawn at different sizes.</li></ul>")
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "selection_test.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    for p in POOLS:
        v = list(value[(p, K)].values())
        f = list(value[(p, "forsch_peak")].values())
        print("%s: %d layouts, Linear peak %.2f to %.2f (median %.2f), Forsch peak %.2f to %.2f; beats chance at a rank sum of %d or less" % (
            p, len(v), min(v), max(v), statistics.median(v), min(f), max(f), next(r["threshold"] for r in results if r["pool"] == p)))
        for r in results:
            if r["pool"] == p:
                print("   %-36s picks %s | ranks %s sum %g (random as good %.1f%%) %s | mean %.2f | forsch sum %g %s%s" % (
                    label(r), " ".join("%.2f" % x for x in r[K]), " ".join("%g" % x for x in r[K + "_ranks"]), r[K + "_sum"], 100 * r[K + "_share"],
                    "BEATS" if r[K + "_beats"] else "no", r[K + "_mean"], r["forsch_peak_sum"], "BEATS" if r["forsch_peak_beats"] else "no",
                    " | with extras: sum %s" % ("%g" % r[K + "_extra_sum"] if r[K + "_extra_sum"] is not None else "n/a") if r["changed"] else ""))
    for (scale, weights), t in totals.items():
        print("%-18s %-14s beats chance in %d of %d pools; mean share of random draws as good %.1f%%" % (scale, weights, t[0], t[1], 100 * t[2] / t[1]))
    for text, ok, seen in checks:
        print("%s  %s  [%s]" % ("HELD  " if ok else "FAILED", text, seen))


if __name__ == "__main__":
    main()
