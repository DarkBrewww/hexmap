#!/usr/bin/env python3
# County direction-error check: does the district result (more direction error, more morph overlap)
# carry over to the mainland counties? README.md gives the design and the predictions, written before
# the county morph scores of these layouts were seen.
#
#   python experiments/county-direction/analyze_county.py
#
# Needs county_sweep_manifest.csv (county_sweep.cjs), county_swaps_manifest.csv (county_swaps.cjs),
# county_morph.csv (score_county_layouts.cjs), metrics/layout_metrics.csv (evidence/evaluate_layouts.py
# --group mainland) and ../swap-test/results/swap_results.csv for the district rates.
#
# Fixed in advance (README.md, Predictions): the five predictions, checked here one by one.
# Added after the results and marked so in the report: which other change tracks the overlap change.
# Writes results/county_layouts.csv, results/county_swaps.csv and results/county_direction.html.
import csv, html, importlib.util, os, statistics, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SWAP_TEST = os.path.join(os.path.dirname(HERE), "swap-test")
spec = importlib.util.spec_from_file_location("analyze_swaps", os.path.join(SWAP_TEST, "analyze_swaps.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
A, MEASURES, ols = S.A, S.MEASURES, S.ols
OUT = os.path.join(HERE, "results")

ARMS = ["lower", "raise", "random"]
ARM_LABEL = {a: S.ARM_LABEL[a] for a in ARMS}
ARM_COLOR = {"lower": "--series-1", "raise": "--series-2", "random": "--series-3"}
MAIN = {"generator-default": "generator", "meulemans-states-p5-d5-s1": "state walls", "meulemans-nostates-p5-d5-s1": "no walls"}
STYLE = S.EXTRA_STYLE + """
td.yes { color: var(--series-3); font-weight: 600; } td.no { color: var(--series-2); font-weight: 600; }
"""


def legend():
    return '<div class="legend">%s</div>' % "".join('<span style="--c: var(%s)">%s</span>' % (ARM_COLOR[a], ARM_LABEL[a]) for a in ARMS)


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def r_squared(columns, y):
    b = ols(columns, y)
    fitted = [b[0] + sum(bk * c[i] for bk, c in zip(b[1:], columns)) for i in range(len(y))]
    my = statistics.fmean(y)
    return 1 - sum((a - f) ** 2 for a, f in zip(y, fitted)) / sum((a - my) ** 2 for a in y)


def main():
    os.makedirs(OUT, exist_ok=True)
    morph = S.load_morph(os.path.join(HERE, "county_morph.csv"))
    metrics = {r["layout"]: r for r in read(os.path.join(HERE, "metrics", "layout_metrics.csv"))}
    district = [r for r in read(os.path.join(SWAP_TEST, "results", "swap_results.csv")) if r["arm"] != "start"]
    rate = {k: ols([[float(r["d_direction"]) for r in district]], [float(r["d_" + k]) for r in district])[1] for k, _ in MEASURES}

    def scores(layout):
        e = metrics[layout]
        out = {"direction": float(e["dir_mean"]), "reversed": int(e["dir_over_90"]), "pairs_kept": int(e["pairs_kept"])}
        out.update(morph[layout])
        return out

    # ---- Part A: across layouts
    layouts, sweep_count = [], 0
    for m in read(os.path.join(HERE, "county_sweep_manifest.csv")):
        if m["status"] == "ok":
            sweep_count += 1
            layouts.append(dict(id=m["id"], source="generator, Noise %s, Transform %s" % (m["noise"], m["transform"]), **scores(m["id"])))
    swaps_manifest = read(os.path.join(HERE, "county_swaps_manifest.csv"))
    for m in swaps_manifest:
        if m["arm"] == "start" and m["start"] != "generator-default":      # generator-default is in the sweep as Noise 0, Transform 1
            layouts.append(dict(id=m["start"], source="Meulemans, " + MAIN[m["start"]], **scores(m["id"])))
    rho = {k: A.spearman([l["direction"] for l in layouts], [l[k] for l in layouts]) for k, _ in MEASURES}
    across = {k: ols([[l["direction"] for l in layouts]], [l[k] for l in layouts])[1] for k, _ in MEASURES}
    with open(os.path.join(OUT, "county_layouts.csv"), "w", newline="", encoding="utf-8") as fh:
        cols = ["id", "source", "direction", "reversed", "pairs_kept"] + [k for k, _ in MEASURES]
        w = csv.writer(fh)
        w.writerow(cols)
        for l in layouts:
            w.writerow([("%.5g" % l[c]) if isinstance(l[c], float) else l[c] for c in cols])

    # ---- Part B: swaps
    rows, worst_dir, count_mismatch = [], 0.0, 0
    for m in swaps_manifest:
        r = dict(id=m["id"], start=m["start"], label=m["start_label"], arm=m["arm"], seed=int(m["seed"]), swaps=int(m["swaps"]),
                 movement=float(m["movement"]), **scores(m["id"]))
        worst_dir = max(worst_dir, abs(r["direction"] - float(m["direction_error"])))
        count_mismatch += (r["reversed"] != int(m["reversed_pairs"])) + (r["pairs_kept"] != int(m["pairs_kept"]))
        rows.append(r)
    keys = ["direction", "reversed", "pairs_kept", "movement"] + [k for k, _ in MEASURES]
    first = {r["start"]: r for r in rows if r["arm"] == "start"}
    for r in rows:
        for k in keys:
            r["d_" + k] = r[k] - first[r["start"]][k]
    starts = list(first)
    swap_rows = [r for r in rows if r["arm"] != "start"]
    steps = sorted({r["swaps"] for r in swap_rows if r["arm"] == "raise"})
    with open(os.path.join(OUT, "county_swaps.csv"), "w", newline="", encoding="utf-8") as fh:
        cols = ["id", "start", "label", "arm", "seed", "swaps"] + keys + ["d_" + k for k in keys]
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([("%.5g" % r[c]) if isinstance(r[c], float) else r[c] for c in cols])

    last = {}
    for r in swap_rows:
        key = (r["start"], r["arm"], r["seed"])
        if key not in last or r["swaps"] > last[key]["swaps"]:
            last[key] = r
    cells = {}
    for (s, arm, _), r in last.items():
        cells.setdefault((s, arm), []).append(r)
    mean = lambda rs, k: statistics.fmean(r[k] for r in rs)

    slopes = {}
    for k, _ in MEASURES:
        d, y = [r["d_direction"] for r in swap_rows], [r["d_" + k] for r in swap_rows]
        slopes[k] = {"all": ols([d], y), "r": A.pearson(d, y),
                     "by_arm": {a: ols([[r["d_direction"] for r in swap_rows if r["arm"] == a]], [r["d_" + k] for r in swap_rows if r["arm"] == a])[1] for a in ARMS}}

    # ---- the five predictions
    slope = 10 * slopes["linear_peak"]["all"][1]
    low, high = 5 * rate["linear_peak"], 20 * rate["linear_peak"]
    lower_cells = [(s, mean(cells[(s, "lower")], "d_linear_peak"), rate["linear_peak"] * mean(cells[(s, "lower")], "d_direction")) for s in starts]
    checks = [
        ("1. Raise arm: the Linear peak is higher at the last checkpoint, from each start",
         all(mean(cells[(s, "raise")], "d_linear_peak") > 0 for s in starts),
         "; ".join("%s %+.2f" % (first[s]["label"], mean(cells[(s, "raise")], "d_linear_peak")) for s in starts)),
        ("2. Random arm: direction error and the Linear peak both go up, from each start",
         all(mean(cells[(s, "random")], "d_direction") > 0 and mean(cells[(s, "random")], "d_linear_peak") > 0 for s in starts),
         "; ".join("%s %+.1f deg, %+.2f" % (first[s]["label"], mean(cells[(s, "random")], "d_direction"), mean(cells[(s, "random")], "d_linear_peak")) for s in starts)),
        ("3. The slope over all swap layouts is between half and twice the district rate (%.1f to %.1f points per 10 degrees)" % (low, high),
         low <= slope <= high, "%.2f points per 10 degrees" % slope),
        ("4. Lower arm: the Linear peak falls by less than the district rate predicts, or does not fall, from each start",
         all(obs > pred for _, obs, pred in lower_cells),
         "; ".join("%s %+.2f (rate predicts %+.2f)" % (first[s]["label"], obs, pred) for s, obs, pred in lower_cells)),
        ("5. Across the %d layouts of Part A, direction error and the Linear peak are positively related" % len(layouts),
         rho["linear_peak"] > 0, "Spearman %+.2f" % rho["linear_peak"]),
    ]

    E = html.escape
    P = ['<!doctype html><html lang="en"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width, initial-scale=1">'
         '<title>County Direction Error</title><style>%s%s</style></head><body><div class="viz-root">' % (A.STYLE, STYLE)]
    P.append('<h1>Direction error on the county layouts</h1><p class="muted">Generated by '
             'experiments/county-direction/analyze_county.py from %d county layouts scored on county_morph.html (mainland '
             'group, 3,108 counties). The design and the predictions are in README.md, written before these scores.</p>'
             % (sweep_count + len(rows)))
    P.append("<h2>Question</h2><p>On the districts, raising direction error raised the morph overlap "
             "(experiments/swap-test). Does that carry over to the counties? Part A compares county layouts with each "
             "other. Part B swaps counties in touching cells to change direction error on purpose, from the three county "
             "layouts on main.</p>")
    P.append("<h2>The five predictions</h2><table class='arms'><tr><th>Prediction</th><th>Held</th><th>Observed</th></tr>")
    for text, ok, seen in checks:
        P.append('<tr><td>%s</td><td class="%s">%s</td><td>%s</td></tr>' % (E(text), "yes" if ok else "no", "yes" if ok else "no", E(seen)))
    P.append("</table><p>Linear peak changes are in percentage points. District rate for the Linear peak: %.2f points per "
             "10 degrees.</p>" % (10 * rate["linear_peak"]))

    P.append("<h2>Part A: across layouts</h2><p>The layouts are on nine grids (the three Transform 0 layouts share one), so this only shows whether direction "
             "error and overlap go together.</p><table class='arms'><tr><th>Layout</th><th>Made by</th>"
             "<th>Direction error (deg)</th><th>Reversed pairs</th><th>Pairs touching</th>%s</tr>"
             % "".join("<th>%s (%%)</th>" % E(lab) for _, lab in MEASURES))
    for l in sorted(layouts, key=lambda l: l["direction"]):
        P.append("<tr><td>%s</td><td>%s</td><td>%.2f</td><td>%d</td><td>%d</td>%s</tr>" % (
            E(l["id"]), E(l["source"]), l["direction"], l["reversed"], l["pairs_kept"], "".join("<td>%.2f</td>" % l[k] for k, _ in MEASURES)))
    P.append("</table><p>Spearman correlation of direction error with each overlap measure, over these %d layouts: %s. "
             "The least-squares line through them rises %.2f points of Linear peak per 10 degrees (a description, not one "
             "of the predictions). The layouts fall into three groups by Noise, so most of this relation is between "
             "Noise levels, as it was on the districts.</p>"
             % (len(layouts), "; ".join("%s %+.2f" % (lab, rho[k]) for k, lab in MEASURES), 10 * across["linear_peak"]))
    P.append('<div class="figs"><figure>%s<figcaption>One point per layout.</figcaption></figure></div>' % A.scatter(
        [l["direction"] for l in layouts], [l["linear_peak"] for l in layouts], [l["id"] for l in layouts],
        "Direction error (deg)", "Linear overlap peak (%)", "County layouts"))

    P.append("<h2>Part B: change at the last checkpoint</h2><p>Change from the start, mean over the three seeds (hover a "
             "cell for each seed). Overlap in percentage points. \"Rate predicts\" is the district rate times the change "
             "of direction error. The lower arm stops when no swap lowers direction error any further.</p>"
             "<table class='arms'><tr><th>Start</th><th>Arm</th><th>Swaps</th><th>Direction (deg)</th><th>Reversed pairs</th>"
             "<th>Pairs touching</th><th>Linear peak</th><th>Rate predicts</th><th>Linear mean</th><th>Forsch peak</th>"
             "<th>Forsch mean</th></tr>")
    for s in starts:
        for arm in ARMS:
            rs = cells[(s, arm)]
            row = ["<td>%s</td><td>%s</td><td>%s</td>" % (E(first[s]["label"]), E(ARM_LABEL[arm]),
                   "/".join(str(n) for n in sorted({r["swaps"] for r in rs})))]
            for k, fmt in (("d_direction", "%+.2f"), ("d_reversed", "%+.1f"), ("d_pairs_kept", "%+.1f")):
                row.append('<td title="seeds: %s">%s</td>' % (", ".join(fmt % r[k] for r in rs), fmt % mean(rs, k)))
            for k in ("linear_peak", None, "linear_mean", "forsch_peak", "forsch_mean"):
                if k is None:
                    row.append("<td>%+.2f</td>" % (rate["linear_peak"] * mean(rs, "d_direction")))
                    continue
                v = mean(rs, "d_" + k)
                row.append('<td class="%s" title="seeds: %s">%+.2f</td>' % ("neg" if v < 0 else "pos", ", ".join("%+.2f" % r["d_" + k] for r in rs), v))
            P.append("<tr>%s</tr>" % "".join(row))
    P.append("</table>")

    P.append("<h2>Overlap as the swaps go on</h2>" + legend())
    for k, lab in MEASURES[:2]:
        lo, hi = min(r[k] for r in rows), max(r[k] for r in rows)
        P.append('<div class="figs three">')
        for s in starts:
            runs = {}
            for arm in ARMS:
                points = {0: [first[s][k]]}
                arm_rows = [r for r in swap_rows if r["start"] == s and r["arm"] == arm]
                seeds = {r["seed"] for r in arm_rows}
                for n in sorted({r["swaps"] for r in arm_rows}):
                    at = [r[k] for r in arm_rows if r["swaps"] == n]
                    if len(at) == len(seeds):
                        points[n] = at
                stopped = [v for key, v in last.items() if key[0] == s and key[1] == arm and v["swaps"] not in points]
                if stopped:          # runs that stopped between checkpoints: one point at their mean
                    points[round(statistics.fmean(v["swaps"] for v in stopped))] = [v[k] for v in cells[(s, arm)]]
                runs[arm] = points
            P.append("<figure>%s</figure>" % S.lines_panel("%s: %s (%%)" % (first[s]["label"].capitalize(), lab), runs, [0] + steps, lo, hi))
        P.append("</div>")

    P.append("<h2>Overlap change against direction-error change</h2><p>Every swap layout, all three starts. The dashed "
             "line is the least-squares fit over all of them.</p>" + legend() + '<div class="figs two">')
    for k, lab in MEASURES:
        pts = [(r["d_direction"], r["d_" + k], r["arm"], r["id"]) for r in swap_rows]
        P.append("<figure>%s<figcaption>%s: %+.2f points per 10 degrees here, %+.2f on the districts. Pearson r %.2f.</figcaption></figure>"
                 % (S.scatter(pts, "Change of direction error (deg)", "Change of overlap (points)", lab, slopes[k]["all"][:2]),
                    E(lab), 10 * slopes[k]["all"][1], 10 * rate[k], slopes[k]["r"]))
    P.append("</div>")
    P.append("<h2>Overlap per 10 degrees: counties and districts</h2><table><tr><th>Overlap</th><th>Districts</th>"
             "<th>Counties, all swap layouts</th><th>Counties / districts</th>%s</tr>" % "".join("<th>%s</th>" % E(ARM_LABEL[a]) for a in ARMS))
    for k, lab in MEASURES:
        P.append("<tr><td>%s</td><td>%+.2f</td><td>%+.2f</td><td>%.2f</td>%s</tr>" % (
            E(lab), 10 * rate[k], 10 * slopes[k]["all"][1], slopes[k]["all"][1] / rate[k],
            "".join("<td>%+.2f</td>" % (10 * slopes[k]["by_arm"][a]) for a in ARMS)))
    P.append("</table><p>The arm columns fit each arm alone, over the three starts.</p>")

    # Exploratory, not in the predictions.
    P.append("<h2>Added after the results: what else changed</h2><p><b>Not planned.</b> R squared of least-squares fits of "
             "the Linear overlap change over the %d swap layouts, on the change of each measure alone and on mean "
             "direction error with pairs touching.</p><table><tr><th>Overlap</th><th>Mean direction error</th>"
             "<th>Reversed pairs</th><th>Pairs touching</th><th>Mean error + pairs touching</th></tr>" % len(swap_rows))
    for k, lab in MEASURES[:2]:
        y = [r["d_" + k] for r in swap_rows]
        col = lambda name: [r["d_" + name] for r in swap_rows]
        P.append("<tr><td>%s</td>%s</tr>" % (E(lab), "".join("<td>%.3f</td>" % r_squared(c, y) for c in (
            [col("direction")], [col("reversed")], [col("pairs_kept")], [col("direction"), col("pairs_kept")]))))
    P.append("</table>")
    P.append("<h2>Limits</h2><ul><li>Three starts and three seeds per arm; checkpoints of one run are not independent.</li>"
             "<li>The raise arm takes direction error to about %.0f degrees, above every layout of Part A (the highest "
             "is %.1f), so the slope is measured over a wider range than these layouts cover.</li>"
             "<li>Part A has %d layouts on nine grids.</li><li>Mainland counties only, as in the county headline "
             "numbers.</li></ul>" % (max(r["direction"] for r in rows), max(l["direction"] for l in layouts), len(layouts)))
    P.append("<p class=\"muted\">Checks: direction error of county_swaps.cjs and dir_mean of evaluate_layouts.py differ by at most "
             "%.1e degrees; reversed pairs and pairs touching differ in %d cases.</p>" % (worst_dir, count_mismatch))
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "county_direction.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    print("district rates per 10 deg: " + ", ".join("%s %+.2f" % (k, 10 * rate[k]) for k, _ in MEASURES))
    print("Part A (%d layouts):" % len(layouts))
    for l in sorted(layouts, key=lambda l: l["direction"]):
        print("   %-30s dir %.2f rev %4d kept %d | lin peak %.2f mean %.2f | forsch peak %.2f mean %.2f" % (
            l["id"], l["direction"], l["reversed"], l["pairs_kept"], l["linear_peak"], l["linear_mean"], l["forsch_peak"], l["forsch_mean"]))
    print("   Spearman with direction error: " + ", ".join("%s %+.2f" % (k, rho[k]) for k, _ in MEASURES))
    print("   slope across layouts per 10 deg: " + ", ".join("%s %+.2f" % (k, 10 * across[k]) for k, _ in MEASURES))
    print("Part B:")
    for s in starts:
        f = first[s]
        print(" %s (%s): dir %.2f, lin peak %.2f mean %.2f, forsch peak %.2f mean %.2f" % (
            s, f["label"], f["direction"], f["linear_peak"], f["linear_mean"], f["forsch_peak"], f["forsch_mean"]))
        for arm in ARMS:
            rs = cells[(s, arm)]
            print("   %-7s swaps %-12s d_dir %+6.2f d_rev %+7.1f d_kept %+8.1f | lin peak %+.2f (rate %+.2f) mean %+.2f | forsch peak %+.2f mean %+.2f" % (
                arm, "/".join(str(n) for n in sorted({r["swaps"] for r in rs})), mean(rs, "d_direction"), mean(rs, "d_reversed"),
                mean(rs, "d_pairs_kept"), mean(rs, "d_linear_peak"), rate["linear_peak"] * mean(rs, "d_direction"),
                mean(rs, "d_linear_mean"), mean(rs, "d_forsch_peak"), mean(rs, "d_forsch_mean")))
    for k, _ in MEASURES:
        print("%-12s per 10 deg: counties %+.2f (r %.2f), districts %+.2f, ratio %.2f | by arm %s" % (
            k, 10 * slopes[k]["all"][1], slopes[k]["r"], 10 * rate[k], slopes[k]["all"][1] / rate[k],
            " ".join("%s %+.2f" % (a, 10 * slopes[k]["by_arm"][a]) for a in ARMS)))
    for text, ok, seen in checks:
        print("%s  %s  [%s]" % ("HELD  " if ok else "FAILED", text, seen))
    print("checks: max |dir_mean - manifest| %.2e, count mismatches %d" % (worst_dir, count_mismatch))


if __name__ == "__main__":
    main()
