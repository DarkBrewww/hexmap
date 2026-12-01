#!/usr/bin/env python3
# Held test analysis: does the morph overlap follow the number of reversed neighbour pairs, or the mean
# direction error? README.md gives the design and the predictions, written before the scores were seen.
#
#   python experiments/swap-test/analyze_held.py
#
# Needs held_manifest.csv (make_swaps.cjs --arms fewer-reversed,more-reversed,lower-mean,raise-mean
# --out experiments/swap-test/held.json), held_morph.csv (evidence/morph_scores.cjs),
# held-metrics/layout_metrics.csv (evidence/evaluate_layouts.py) and results/swap_results.csv of the first
# test (analyze_swaps.py), which gives the two rates the predictions use.
#
# Fixed in advance:
#   - per start and arm, the change of each overlap measure at the run's last checkpoint (mean over the
#     seeds), against the change predicted by each rate from the measured changes
#   - over all held-test swap layouts, one least-squares fit of the overlap change on the change of mean
#     direction error and the change of the number of reversed pairs together
# Writes results/held_results.csv and results/held_test.html.
import csv, html, importlib.util, os, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("analyze_swaps", os.path.join(HERE, "analyze_swaps.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
A, OUT, MEASURES, ols = S.A, S.OUT, S.MEASURES, S.ols

ARMS = ["fewer-reversed", "more-reversed", "lower-mean", "raise-mean"]
ARM_LABEL = {"fewer-reversed": "Fewer reversed pairs", "more-reversed": "More reversed pairs",
             "lower-mean": "Lower mean only", "raise-mean": "Raise mean only"}
# Hue says which measure the arm changes, fill says the direction: hollow lowers it, filled raises it.
ARM_MARK = {"fewer-reversed": "s2h", "more-reversed": "s2", "lower-mean": "s1h", "raise-mean": "s1"}
ARM_COLOR = {"fewer-reversed": "--series-2", "more-reversed": "--series-2", "lower-mean": "--series-1", "raise-mean": "--series-1"}
STYLE = S.EXTRA_STYLE + """
svg .s2h { fill: var(--surface-1); stroke: var(--series-2); stroke-width: 2; }
svg .diag { stroke: var(--text-muted); stroke-width: 1.5; stroke-dasharray: 4 3; }
td.win { font-weight: 600; }
"""


def legend():
    return '<div class="legend">%s</div>' % "".join(
        '<span%s style="--c: var(%s)">%s</span>' % (' class="hollow"' if ARM_MARK[a].endswith("h") else "", ARM_COLOR[a], ARM_LABEL[a])
        for a in ARMS)


def diagonal_scatter(points, xlabel, ylabel, title):
    # points: (predicted, observed, arm, name); equal scales on both axes and the line observed = predicted.
    W, H, L, R, T, B = 400, 360, 52, 16, 28, 44
    lo = min(min(p[0], p[1]) for p in points)
    hi = max(max(p[0], p[1]) for p in points)
    ticks = A.nice_ticks(lo, hi)
    v0, v1 = ticks[0], ticks[-1]
    sx = lambda v: L + (v - v0) / (v1 - v0) * (W - L - R)
    sy = lambda v: H - B - (v - v0) / (v1 - v0) * (H - T - B)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, html.escape(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, html.escape(title)))
    for t in ticks:
        cls = "zero" if t == 0 else "grid"
        s.append('<line class="%s" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (cls, L, W - R, sy(t), sy(t)))
        s.append('<line class="%s" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (cls, sx(t), sx(t), T, H - B))
        s.append('<text x="%g" y="%g" text-anchor="end">%s</text>' % (L - 6, sy(t) + 4, A.fmt(t) if t else "0"))
        s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % (sx(t), H - B + 16, A.fmt(t) if t else "0"))
    s.append('<line class="diag" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (sx(v0), sx(v1), sy(v0), sy(v1)))
    s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % ((L + W - R) / 2, H - 6, html.escape(xlabel)))
    s.append('<text transform="translate(12,%g) rotate(-90)" text-anchor="middle">%s</text>' % ((T + H - B) / 2, html.escape(ylabel)))
    for arm in ARMS:
        for x, y, arm_, name in points:
            if arm_ == arm:
                tip = "%s\n%s\npredicted %+.2f, observed %+.2f" % (name, ARM_LABEL[arm], x, y)
                s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="8"/>'
                         '<circle class="%s" cx="%g" cy="%g" r="4"/></g>' % (html.escape(tip), sx(x), sy(y), ARM_MARK[arm], sx(x), sy(y)))
    s.append("</svg>")
    return "".join(s)


def main():
    with open(os.path.join(OUT, "swap_results.csv"), newline="", encoding="utf-8") as fh:
        first_test = [r for r in csv.DictReader(fh) if r["arm"] != "start"]
    # The two rates of the first test: each measure's change fitted alone on each change, over its swap layouts.
    rate = {}
    for k, _ in MEASURES:
        y = [float(r["d_" + k]) for r in first_test]
        rate[(k, "mean")] = ols([[float(r["d_direction"]) for r in first_test]], y)[1]
        rate[(k, "reversed")] = ols([[float(r["d_dir_over_90"]) for r in first_test]], y)[1]

    with open(os.path.join(HERE, "held_manifest.csv"), newline="", encoding="utf-8") as fh:
        manifest = list(csv.DictReader(fh))
    morph = S.load_morph(os.path.join(HERE, "held_morph.csv"))
    with open(os.path.join(HERE, "held-metrics", "layout_metrics.csv"), newline="", encoding="utf-8") as fh:
        metrics = {r["layout"]: r for r in csv.DictReader(fh)}

    rows, worst_dir, count_mismatch = [], 0.0, 0
    for m in manifest:
        r = {"id": m["id"], "start": m["start"], "label": m["start_label"], "arm": m["arm"], "seed": int(m["seed"]),
             "swaps": int(m["swaps"]), "direction": float(m["direction_error"]), "reversed": int(m["reversed_pairs"]),
             "movement": float(m["movement"])}
        if r["id"] not in morph:
            sys.exit("no morph scores for " + r["id"])
        r.update(morph[r["id"]])
        e = metrics[r["id"]]
        worst_dir = max(worst_dir, abs(float(e["dir_mean"]) - r["direction"]))
        count_mismatch += int(e["dir_over_90"]) != r["reversed"]
        r["pairs_kept"] = int(e["pairs_kept"])
        rows.append(r)
    keys = ["direction", "reversed", "movement", "pairs_kept"] + [k for k, _ in MEASURES]
    first = {r["start"]: r for r in rows if r["arm"] == "start"}
    for r in rows:
        for k in keys:
            r["d_" + k] = r[k] - first[r["start"]][k]
        for k, _ in MEASURES:
            r["from_reversed_" + k] = rate[(k, "reversed")] * r["d_reversed"]
            r["from_mean_" + k] = rate[(k, "mean")] * r["d_direction"]
    starts = list(first)
    swap_rows = [r for r in rows if r["arm"] != "start"]

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "held_results.csv"), "w", newline="", encoding="utf-8") as fh:
        cols = (["id", "start", "label", "arm", "seed", "swaps"] + keys + ["d_" + k for k in keys]
                + [p + k for k, _ in MEASURES for p in ("from_reversed_", "from_mean_")])
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([("%.5g" % r[c]) if isinstance(r[c], float) else r[c] for c in cols])

    last = {}
    for r in swap_rows:
        key = (r["start"], r["arm"], r["seed"])
        if key not in last or r["swaps"] > last[key]["swaps"]:
            last[key] = r
    cells = {}          # (start, arm) -> list of last-checkpoint rows
    for (s, arm, _), r in last.items():
        cells.setdefault((s, arm), []).append(r)
    mean = lambda rs, k: statistics.fmean(r[k] for r in rs)

    # How far each rate's prediction is from what was observed, over the start-and-arm cells.
    gap = {(k, which): statistics.fmean(abs(mean(rs, "d_" + k) - mean(rs, "from_%s_%s" % (which, k))) for rs in cells.values())
           for k, _ in MEASURES for which in ("reversed", "mean")}
    joint = {}
    for k, _ in MEASURES:
        y = [r["d_" + k] for r in swap_rows]
        fits = {}
        for names in (("direction",), ("reversed",), ("direction", "reversed")):
            cols = [[r["d_" + n] for r in swap_rows] for n in names]
            b = ols(cols, y)
            fitted = [b[0] + sum(bk * c[i] for bk, c in zip(b[1:], cols)) for i in range(len(y))]
            my = statistics.fmean(y)
            fits[names] = (dict(zip(names, b[1:])), 1 - sum((a - f) ** 2 for a, f in zip(y, fitted)) / sum((a - my) ** 2 for a in y))
        joint[k] = fits

    E = html.escape
    P = ['<!doctype html><html lang="en"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width, initial-scale=1">'
         '<title>Reversed Pairs Held Test</title><style>%s%s</style></head><body><div class="viz-root">' % (A.STYLE, STYLE)]
    P.append('<h1>Held test: reversed pairs or mean direction error?</h1><p class="muted">Generated by '
             'experiments/swap-test/analyze_held.py from %d layouts made by make_swaps.cjs and scored on the morph page by '
             'evidence/morph_scores.cjs. The design and predictions are in README.md, written before these scores.</p>' % len(rows))
    P.append("<h2>Question</h2><p>In the first swap test (swap_test.html), lowering mean direction error helped the "
             "poor layouts but made the good one worse. The number of <b>reversed</b> map-neighbour pairs, pairs with a "
             "direction error over 90 degrees, tracked the overlap better. That was found after the fact. Here each "
             "arm changes one of the two measures while the other is held, so the two can be told apart.</p>")
    P.append("<ul><li><b>Fewer reversed pairs / More reversed pairs</b>: change the count; mean direction error stays "
             "within 0.25 degrees of the start.</li><li><b>Lower mean only / Raise mean only</b>: change the mean; no pair "
             "crosses 90 degrees either way.</li></ul><p>Predictions use the first test's rates, each fitted alone over its "
             "141 swap layouts:</p><table><tr><th>Overlap</th><th>Per 10 reversed pairs</th><th>Per 10 degrees of mean "
             "direction error</th></tr>")
    for k, lab in MEASURES:
        P.append("<tr><td>%s</td><td>%+.2f</td><td>%+.2f</td></tr>" % (E(lab), 10 * rate[(k, "reversed")], 10 * rate[(k, "mean")]))
    P.append("</table><p>If reversed pairs drive the overlap, the count arms move it by about the first rate and the mean "
             "arms barely move it. If mean direction error drives it, the other way round.</p>")
    P.append("<p>Checks: direction error matches dir_mean of evaluate_layouts.py within %.1e degrees, and the reversed "
             "count matches dir_over_90 for %d of %d layouts.</p>" % (worst_dir, len(rows) - count_mismatch, len(rows)))

    def change_table(measures):
        P.append("<table class='arms'><tr><th>Start</th><th>Arm</th><th>Swaps</th><th>Mean error (deg)</th>"
                 "<th>Reversed pairs</th><th>Pairs touching</th>%s</tr>"
                 % "".join("<th>%s: observed</th><th>from reversed</th><th>from mean</th>" % E(lab) for _, lab in measures))
        for s in starts:
            for arm in ARMS:
                rs = cells[(s, arm)]
                row = ["<td>%s</td><td>%s</td><td>%s</td>" % (E(first[s]["label"]), E(ARM_LABEL[arm]),
                       "/".join(str(n) for n in sorted({r["swaps"] for r in rs})))]
                for k, fmt in (("d_direction", "%+.2f"), ("d_reversed", "%+.1f"), ("d_pairs_kept", "%+.1f")):
                    row.append('<td title="seeds: %s">%s</td>' % (", ".join(fmt % r[k] for r in rs), fmt % mean(rs, k)))
                for k, _ in measures:
                    obs, fr, fm = mean(rs, "d_" + k), mean(rs, "from_reversed_" + k), mean(rs, "from_mean_" + k)
                    closer = "reversed" if abs(obs - fr) < abs(obs - fm) else "mean"
                    row.append('<td class="%s" title="seeds: %s">%+.2f</td>' % ("neg" if obs < 0 else "pos",
                               ", ".join("%+.2f" % r["d_" + k] for r in rs), obs))
                    row.append('<td%s>%+.2f</td><td%s>%+.2f</td>' % (' class="win"' if closer == "reversed" else "", fr,
                                                                  ' class="win"' if closer == "mean" else "", fm))
                P.append("<tr>%s</tr>" % "".join(row))
        P.append("</table>")

    P.append("<h2>Change at the last checkpoint</h2><p>Change from the start, mean over the seeds (hover a cell for each "
             "seed). Overlap in percentage points. \"From reversed\" and \"from mean\" are what each rate predicts from the "
             "measured changes; the closer one is in bold. Pairs touching (map neighbours whose cells still touch) is not "
             "held and is shown to see what else moved.</p>")
    change_table(MEASURES[:2])
    P.append("<p>The same for the Forsch hybrid morph:</p>")
    change_table(MEASURES[2:])

    P.append("<h2>Which prediction fits</h2><p>Mean absolute gap between observed and predicted change over the %d "
             "start-and-arm cells above, in percentage points; and one fit over all %d held-test swap layouts with both "
             "changes together.</p><table><tr><th>Overlap</th><th>Gap, from reversed</th><th>Gap, from mean</th>"
             "<th>Joint fit: per 10 reversed pairs</th><th>Joint fit: per 10 deg of mean</th><th>R squared, joint</th>"
             "<th>R squared, reversed alone</th><th>R squared, mean alone</th></tr>" % (len(cells), len(swap_rows)))
    for k, lab in MEASURES:
        f = joint[k]
        P.append("<tr><td>%s</td><td>%.2f</td><td>%.2f</td><td>%+.2f</td><td>%+.2f</td><td>%.3f</td><td>%.3f</td><td>%.3f</td></tr>"
                 % (E(lab), gap[(k, "reversed")], gap[(k, "mean")], 10 * f[("direction", "reversed")][0]["reversed"],
                    10 * f[("direction", "reversed")][0]["direction"], f[("direction", "reversed")][1],
                    f[("reversed",)][1], f[("direction",)][1]))
    P.append("</table>")

    # Exploratory, added after these results: both tests pooled, and neighbour contact as a third measure.
    with open(os.path.join(OUT, "swap_results.csv"), newline="", encoding="utf-8") as fh:
        first_rows = [{"d_direction": float(r["d_direction"]), "d_reversed": float(r["d_dir_over_90"]),
                       "d_pairs_kept": float(r["d_pairs_kept"]), **{"d_" + k: float(r["d_" + k]) for k, _ in MEASURES}}
                      for r in csv.DictReader(fh) if r["arm"] != "start"]
    P.append("<h2>Added after the results: both tests together</h2><p><b>Not planned.</b> R squared of single and joint "
             "least-squares fits of the Linear overlap change, in the first test (%d swap layouts), this test (%d) and "
             "both. Pairs touching is the number of map neighbours whose cells still touch.</p><table><tr><th>Overlap</th>"
             "<th>Layouts</th><th>Mean error</th><th>Reversed pairs</th><th>Pairs touching</th><th>Mean error + pairs "
             "touching</th></tr>" % (len(first_rows), len(swap_rows)))
    for k, lab in MEASURES[:2]:
        for name, group in (("First test", first_rows), ("Held test", swap_rows), ("Both", first_rows + swap_rows)):
            y = [r["d_" + k] for r in group]
            my = statistics.fmean(y)
            out = []
            for names in (("direction",), ("reversed",), ("pairs_kept",), ("direction", "pairs_kept")):
                cols = [[r["d_" + n] for r in group] for n in names]
                b = ols(cols, y)
                fitted = [b[0] + sum(bk * c[i] for bk, c in zip(b[1:], cols)) for i in range(len(y))]
                out.append("<td>%.3f</td>" % (1 - sum((a - f) ** 2 for a, f in zip(y, fitted)) / sum((a - my) ** 2 for a in y)))
            P.append("<tr><td>%s</td><td>%s</td>%s</tr>" % (E(lab), name, "".join(out)))
    P.append("</table><p>Mean direction error is the best single measure over both tests. Neighbour contact adds a "
             "little on top of it, and it may explain cases such as the good start's lower-mean arm, which lost pairs "
             "touching while its mean error went down and its overlap went up. That is a reading of these runs, not a "
             "test.</p>")

    P.append("<h2>Observed against predicted</h2><p>Every held-test swap layout. On the dashed line the prediction is "
             "exact. Orange arms change the reversed count, blue arms change the mean; hollow marks lower the measure, "
             "filled marks raise it.</p>" + legend() + '<div class="figs two">')
    for k, lab in MEASURES[:2]:
        for which, name in (("reversed", "reversed pairs"), ("mean", "mean direction error")):
            pts = [(r["from_%s_%s" % (which, k)], r["d_" + k], r["arm"], r["id"]) for r in swap_rows]
            P.append("<figure>%s<figcaption>%s, predicted from %s. Mean gap per layout %.2f points.</figcaption></figure>"
                     % (diagonal_scatter(pts, "Predicted change (points)", "Observed change (points)", "%s, from %s" % (lab, name)),
                        E(lab), E(name), statistics.fmean(abs(p[1] - p[0]) for p in pts)))
    P.append("</div>")
    P.append("<h2>Limits</h2><ul><li>Three starts on one fixed grid, one generator, three seeds per arm. Checkpoints of "
             "one run are not independent.</li><li>Holding one measure limits the swaps, so most held runs stop before 80 "
             "swaps; each run's last layout is scored.</li><li>The count arms also change how many map neighbours still "
             "touch (see the table), so this test separates the count from the mean, not from neighbour contact.</li>"
             "<li>90 degrees is the cut of evaluate_layouts.py's dir_over_90; other cuts were not tried.</li></ul>")
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "held_test.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    for k, _ in MEASURES:
        print("rate %-12s per 10 reversed %+.2f  per 10 deg %+.2f" % (k, 10 * rate[(k, "reversed")], 10 * rate[(k, "mean")]))
    for s in starts:
        print("%s (%s): dir %.2f, reversed %d, lin peak %.2f" % (s, first[s]["label"], first[s]["direction"], first[s]["reversed"], first[s]["linear_peak"]))
        for arm in ARMS:
            rs = cells[(s, arm)]
            print("   %-15s d_dir %+6.2f d_rev %+6.1f d_kept %+6.1f | lin peak %+.2f (rev %+.2f, mean %+.2f) | lin mean %+.2f (rev %+.2f, mean %+.2f)" % (
                arm, mean(rs, "d_direction"), mean(rs, "d_reversed"), mean(rs, "d_pairs_kept"),
                mean(rs, "d_linear_peak"), mean(rs, "from_reversed_linear_peak"), mean(rs, "from_mean_linear_peak"),
                mean(rs, "d_linear_mean"), mean(rs, "from_reversed_linear_mean"), mean(rs, "from_mean_linear_mean")))
    for k, _ in MEASURES:
        f = joint[k]
        print("%-12s gap rev %.2f mean %.2f | joint per10rev %+.2f per10deg %+.2f R2 %.3f | alone R2 rev %.3f mean %.3f" % (
            k, gap[(k, "reversed")], gap[(k, "mean")], 10 * f[("direction", "reversed")][0]["reversed"],
            10 * f[("direction", "reversed")][0]["direction"], f[("direction", "reversed")][1], f[("reversed",)][1], f[("direction",)][1]))
    print("checks: max |dir_mean - manifest| %.2e, reversed count mismatches %d" % (worst_dir, count_mismatch))


if __name__ == "__main__":
    main()
