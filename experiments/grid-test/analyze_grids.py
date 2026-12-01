#!/usr/bin/env python3
# Grid test analysis: does the grid itself change the morph overlap? README.md gives the design and the
# predictions, written before the scores were seen.
#
#   python experiments/grid-test/analyze_grids.py
#
# Needs grids_manifest.csv (make_grid_layouts.cjs), grids_morph.csv (evidence/morph_scores.cjs),
# grids-metrics/layout_metrics.csv (evidence/evaluate_layouts.py), the six Noise 0 layouts of
# ../fixed-grid-overlap/results/candidates_table.csv and, for the last table,
# ../contact-test/results/contact_results.csv.
#
# Fixed in advance (README.md, Predictions): the six predictions, checked here one by one.
# Everything under "Described, not predicted" was not.
# Writes results/grid_variants.csv, results/grid_settings.csv and results/grid_test.html.
import csv, html, importlib.util, os, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("analyze_swaps", os.path.join(EXP, "swap-test", "analyze_swaps.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
A, ols = S.A, S.ols
OUT = os.path.join(HERE, "results")
E = html.escape
SCORES = [("linear_peak", "Linear peak"), ("linear_mean", "Linear mean"), ("forsch_peak", "Forsch peak"), ("forsch_mean", "Forsch mean")]
SETTINGS = [("shape", "Shape"), ("transform", "Transform"), ("smooth", "Smooth"), ("shift", "Shift")]
STYLE = S.EXTRA_STYLE + """
td.yes { color: var(--series-3); font-weight: 600; } td.no { color: var(--series-2); font-weight: 600; }
td.left, th.left { text-align: left; } h3 { font-size: 15px; margin: 20px 0 6px; } td:first-child { white-space: nowrap; }
svg .ctx { fill: var(--text-muted); stroke: var(--surface-1); stroke-width: 2; }
.legend span.ctx { --c: var(--text-muted); }
"""


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_morph(path):
    frames = defaultdict(list)
    for r in read(path):
        frames[(r["layout"], r["method"])].append((float(r["overlap_pct"]), int(r["self_crossing_districts"]), float(r["area_change_rate"])))
    out = defaultdict(dict)
    for (layout, method), f in frames.items():
        out[layout][method + "_peak"] = max(x[0] for x in f)
        out[layout][method + "_mean"] = statistics.fmean(x[0] for x in f)
        out[layout][method + "_crossing"] = max(x[1] for x in f)
        out[layout]["area_change"] = statistics.fmean(x[2] for x in f)
    return out


def scatter(groups, xlabel, ylabel, title):
    # groups: (mark class, [(x, y, name)]); one mark class per group
    W, H, L, R, T, B = 460, 320, 52, 16, 28, 44
    xs = [p[0] for _, pts in groups for p in pts]
    ys = [p[1] for _, pts in groups for p in pts]
    xt, yt = A.nice_ticks(min(xs), max(xs)), A.nice_ticks(min(ys), max(ys))
    x0, x1, y0, y1 = xt[0], xt[-1], yt[0], yt[-1]
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    sy = lambda v: H - B - (v - y0) / (y1 - y0) * (H - T - B)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, E(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, E(title)))
    for t in yt:
        s.append('<line class="grid" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, sy(t), sy(t)))
        s.append('<text x="%g" y="%g" text-anchor="end">%s</text>' % (L - 6, sy(t) + 4, A.fmt(t)))
    for t in xt:
        s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % (sx(t), H - B + 16, A.fmt(t)))
    s.append('<line class="axis" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, H - B, H - B))
    s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % ((L + W - R) / 2, H - 6, E(xlabel)))
    s.append('<text transform="translate(12,%g) rotate(-90)" text-anchor="middle">%s</text>' % ((T + H - B) / 2, E(ylabel)))
    for mark, pts in groups:
        for x, y, name in pts:
            tip = "%s\n%s: %.4g\n%s: %.4g" % (name, xlabel, x, ylabel, y)
            s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="8"/><circle class="%s" cx="%g" cy="%g" r="4"/></g>'
                     % (E(tip), sx(x), sy(y), mark, sx(x), sy(y)))
    s.append("</svg>")
    return "".join(s)


def variance_share(rows, key, y):
    values = [r[y] for r in rows]
    m = statistics.fmean(values)
    total = sum((v - m) ** 2 for v in values)
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r[y])
    return sum(len(g) * (statistics.fmean(g) - m) ** 2 for g in groups.values()) / total


def main():
    os.makedirs(OUT, exist_ok=True)
    morph = load_morph(os.path.join(HERE, "grids_morph.csv"))
    metrics = {r["layout"]: r for r in read(os.path.join(HERE, "grids-metrics", "layout_metrics.csv"))}
    rows, worst_dir, count_mismatch = [], 0, 0
    for m in read(os.path.join(HERE, "grids_manifest.csv")):
        e = metrics[m["id"]]
        worst_dir = max(worst_dir, abs(float(m["direction_error"]) - float(e["dir_mean"])))
        count_mismatch += int(m["pairs_in_contact"]) != int(float(e["pairs_kept"]))
        row = dict(m, direction=float(e["dir_mean"]), contacts=int(float(e["pairs_kept"])), step=float(m["step"]), radius_ratio=float(m["radius_ratio"]),
                   roughness=float(e["roughness"]), shape_iou=float(e["shape_iou"]), location=float(e["loc_mean"]), states_split=int(float(e["states_split"])),
                   hex_pairs=int(float(e["hex_pairs"])))
        row.update(morph[m["id"]])
        rows.append(row)
    part_a = [r for r in rows if r["part"] == "A"]
    part_b = [r for r in rows if r["part"] == "B"]
    starts = list(dict.fromkeys(r["start"] for r in part_a))
    variant = {(r["start"], r["variant"]): r for r in part_a}
    K = "linear_peak"

    # The Noise 0 layouts on the NYU grid.
    nyu = [r for r in read(os.path.join(EXP, "fixed-grid-overlap", "results", "candidates_table.csv")) if float(r["noise"]) == 0]
    nyu_top = max(float(r["linear_overlap_peak"]) for r in nyu)
    stored = next(float(r["linear_overlap_peak"]) for r in nyu if r["layout"] == "fixed-n0-t1")

    # ---- Part A: changes from "same"
    for r in part_a:
        base = variant[(r["start"], "same")]
        for k, _ in SCORES:
            r["d_" + k] = r[k] - base[k]
        r["d_direction"] = r["direction"] - base["direction"]
    with open(os.path.join(OUT, "grid_variants.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "start", "variant", "shape", "step", "radius_ratio", "direction", "pairs_in_contact"] + [k for k, _ in SCORES] + ["d_" + k for k, _ in SCORES] +
                   ["linear_self_crossing_peak", "forsch_self_crossing_peak", "area_change_mean"])
        for r in part_a:
            w.writerow([r["id"], r["start"], r["variant"], r["shape"], "%.5f" % r["step"], "%.4f" % r["radius_ratio"], "%.4f" % r["direction"], r["contacts"]] +
                       ["%.4f" % r[k] for k, _ in SCORES] + ["%.4f" % r["d_" + k] for k, _ in SCORES] + [r["linear_crossing"], r["forsch_crossing"], "%.4f" % r["area_change"]])
    with open(os.path.join(OUT, "grid_settings.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "shape", "transform", "smooth", "shift", "step", "direction", "pairs_in_contact", "hex_pairs", "roughness", "shape_iou", "location", "states_split"] +
                   [k for k, _ in SCORES] + ["linear_self_crossing_peak", "forsch_self_crossing_peak", "area_change_mean"])
        for r in part_b:
            w.writerow([r["id"], r["shape"], r["transform"], r["smooth"], r["shift"], "%.5f" % r["step"], "%.4f" % r["direction"], r["contacts"], r["hex_pairs"],
                        "%.4f" % r["roughness"], "%.4f" % r["shape_iou"], "%.4f" % r["location"], r["states_split"]] + ["%.4f" % r[k] for k, _ in SCORES] +
                       [r["linear_crossing"], r["forsch_crossing"], "%.4f" % r["area_change"]])

    # ---- the predictions
    get = lambda s, v, k=K: variant[(s, v)][k]
    d = lambda s, v, k=K: variant[(s, v)]["d_" + k]
    checks = []
    shifts = [(s, v) for s in starts for v in ("shift-x2", "shift-y2")]
    checks.append(("1. Shift: Linear peak and mean within 0.1 points of the unchanged layout",
                   all(abs(d(s, v)) <= 0.1 and abs(d(s, v, "linear_mean")) <= 0.1 for s, v in shifts),
                   "largest change: peak %.3f, mean %.3f points" % (max(abs(d(s, v)) for s, v in shifts), max(abs(d(s, v, "linear_mean")) for s, v in shifts))))
    scales = [(s, v) for s in starts for v in ("scale-0p8", "scale-1p25")]
    checks.append(("2. Scale: Linear peak within 0.1 points of the unchanged layout", all(abs(d(s, v)) <= 0.1 for s, v in scales),
                   "largest change of the peak %.3f points; of the mean %.3f" % (max(abs(d(s, v)) for s, v in scales), max(abs(d(s, v, "linear_mean")) for s, v in scales))))
    full = {s: variant[(s, "radius-1")] if (s, "radius-1") in variant else variant[(s, "same")] for s in starts}
    checks.append(("3. Hexagon size: radius-0p6 has a lower Linear peak than the full-size layout of the same start",
                   all(get(s, "radius-0p6") < full[s][K] for s in starts),
                   "; ".join("%s: %.2f%% at 0.6 against %.2f%% at full size" % (s, get(s, "radius-0p6"), full[s][K]) for s in starts)))
    peaks = [r[K] for r in part_b]
    checks.append(("4. Spread across grids: at least 1 point between the lowest and the highest Linear peak", max(peaks) - min(peaks) >= 1,
                   "%.2f%% to %.2f%%, a spread of %.2f points over %d layouts" % (min(peaks), max(peaks), max(peaks) - min(peaks), len(part_b))))
    rho = A.spearman([r["direction"] for r in part_b], peaks)
    checks.append(("5. Direction error across grids: Spearman correlation with the Linear peak below +0.5", rho < 0.5, "%+.2f" % rho))
    above = sum(1 for v in peaks if v > nyu_top)
    checks.append(("6. Generated grids against the NYU grid: more than half above %.2f%%" % nyu_top, above > len(peaks) / 2, "%d of %d" % (above, len(peaks))))

    # ---- described, not predicted
    numeric = [("direction", "Direction error"), ("contacts", "Pairs in contact"), ("step", "Hex step"), ("hex_pairs", "Touching cell pairs"),
               ("roughness", "Roughness"), ("shape_iou", "Shape IoU"), ("location", "Location"), ("states_split", "States split"), ("area_change", "Area change, mean")]
    order = {"shift": ["none", "x", "y", "xy"]}
    numeric_first = lambda v: (0, float(v)) if v.replace(".", "").isdigit() else (1, v)
    by_setting = {key: order.get(key) or sorted({r[key] for r in part_b}, key=numeric_first) for key, _ in SETTINGS}
    shares = {key: {k: variance_share(part_b, key, k) for k, _ in SCORES} for key, _ in SETTINGS}
    correlations = {k: {n: A.spearman([r[n] for r in part_b], [r[k] for r in part_b]) for n, _ in numeric} for k, _ in SCORES}
    contact_file = os.path.join(EXP, "contact-test", "results", "contact_results.csv")
    expected = None
    if os.path.exists(contact_file):
        test = [r for r in read(contact_file) if r["arm"] != "start"]
        both = ols([[float(r["d_direction"]) for r in test], [float(r["pairs_lost"]) for r in test]], [float(r["d_linear_peak"]) for r in test])
        base = full["nyu-n0-t1"]            # the NYU start with hexagons at full size, as the generator draws them
        for r in part_b:
            r["expected"] = base[K] + both[1] * (r["direction"] - base["direction"]) + both[2] * (base["contacts"] - r["contacts"])
            r["extra"] = r[K] - r["expected"]
        expected = (both, base)

    # ---------------------------------------------------------------- page
    P = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
         "<title>Grid test</title><style>%s</style></head><body><div class='viz-root'>" % (A.STYLE + STYLE)]
    P.append("<h1>Grid test: does the grid itself change the morph overlap?</h1><p>Part A keeps every district in its cell and changes the "
             "grid. Part B runs the generator at Noise 0 over its grid settings. %d layouts.</p>" % len(rows))
    P.append("<h2>The predictions</h2><p>Written in README.md before the morph scores of these layouts were seen.</p>"
             "<table><tr><th>Prediction</th><th>Held</th><th class='left'>Observed</th></tr>")
    for text, ok, seen in checks:
        P.append("<tr><td>%s</td><td class='%s'>%s</td><td class='left'>%s</td></tr>" % (E(text), "yes" if ok else "no", "yes" if ok else "no", E(seen)))
    P.append("</table>")

    P.append("<h2>Part A: the same assignment on a changed grid</h2><p>Changes are from <code>same</code>, in points. The NYU start written as a "
             "generated layout scores %.3f%%, and %.3f%% in <code>../fixed-grid-overlap/</code>.</p>" % (get("nyu-n0-t1", "same"), stored))
    for s in starts:
        P.append("<h3>%s</h3><table><tr><th>Variant</th><th>Hexagon size</th><th>Direction error (deg)</th><th>Pairs in contact</th><th>Linear peak (%%)</th>"
                 "<th>Change</th><th>Linear mean, change</th><th>Forsch peak (%%)</th><th>Change</th><th>Forsch mean, change</th>"
                 "<th>Self-crossing peak, Linear / Forsch</th><th>Area change, mean</th></tr>" % E(s))
        for r in part_a:
            if r["start"] != s:
                continue
            P.append("<tr><td>%s</td><td>%.3f</td><td>%.1f</td><td>%d</td><td>%.2f</td><td>%+.2f</td><td>%+.2f</td><td>%.2f</td><td>%+.2f</td><td>%+.2f</td><td>%d / %d</td><td>%.3f</td></tr>"
                     % (E(r["variant"]), r["radius_ratio"], r["direction"], r["contacts"], r[K], r["d_" + K], r["d_linear_mean"], r["forsch_peak"],
                        r["d_forsch_peak"], r["d_forsch_mean"], r["linear_crossing"], r["forsch_crossing"], r["area_change"]))
        P.append("</table>")

    nyu_full, nyu_same = variant[("nyu-n0-t1", "radius-1")], variant[("nyu-n0-t1", "same")]
    P.append("<p>The NYU grid draws its hexagons at %.3f of full size and the generator at full size. Drawn at full size, the NYU start has a "
             "Linear peak of %.2f%% in place of %.2f%% (Forsch %.2f%% in place of %.2f%%). The generator start at the same size has %.2f%% "
             "(Forsch %.2f%%).</p>" % (nyu_same["radius_ratio"], nyu_full[K], nyu_same[K], nyu_full["forsch_peak"], nyu_same["forsch_peak"],
                                    get("gen-default", "same"), get("gen-default", "same", "forsch_peak")))
    P.append("<h2>Part B: the generator's grid settings</h2><p>%d layouts at Noise 0. The grey marks are the six Noise 0 layouts on the NYU grid "
             "(hexagons drawn at 0.958 of full size).</p>" % len(part_b))
    P.append("<div class='legend'><span style='--c: var(--series-1)'>Transform 0</span><span style='--c: var(--series-2)'>Transform 0.5</span>"
             "<span style='--c: var(--series-3)'>Transform 1</span><span class='ctx'>NYU grid, Noise 0</span></div><div class='figs two'>")
    marks = dict(zip(by_setting["transform"], ("s1", "s2", "s3")))
    groups = [(marks[t], [(r["direction"], r[K], r["id"]) for r in part_b if r["transform"] == t]) for t in by_setting["transform"]]
    groups.append(("ctx", [(float(r["dir_mean"]), float(r["linear_overlap_peak"]), r["layout"]) for r in nyu]))
    P.append("<figure>%s<figcaption>Spearman over the %d generated layouts: %+.2f.</figcaption></figure>"
             % (scatter(groups, "Direction error (deg)", "Linear overlap, peak (%)", "Direction error and Linear peak"), len(part_b), rho))
    groups = [(marks[t], [(r["step"], r[K], r["id"]) for r in part_b if r["transform"] == t]) for t in by_setting["transform"]]
    P.append("<figure>%s<figcaption>Spearman: %+.2f. Transform changes the footprint, and with it the hex step.</figcaption></figure></div>"
             % (scatter(groups, "Hex step (screen units)", "Linear overlap, peak (%)", "Hex step and Linear peak"), correlations[K]["step"]))

    P.append("<h3>Described, not predicted: which setting goes with the overlap</h3><p>Share of the variance of each score between the values of "
             "one setting, and the mean peak at each value.</p><table><tr><th>Setting</th>%s<th class='left'>Mean Linear peak by value</th><th class='left'>Mean Forsch peak by value</th></tr>"
             % "".join("<th>%s</th>" % E(lab) for _, lab in SCORES))
    for key, lab in SETTINGS:
        means = ", ".join("%s %.2f%%" % (v, statistics.fmean(r[K] for r in part_b if r[key] == v)) for v in by_setting[key])
        forsch = ", ".join("%s %.2f%%" % (v, statistics.fmean(r["forsch_peak"] for r in part_b if r[key] == v)) for v in by_setting[key])
        P.append("<tr><td>%s</td>%s<td class='left'>%s</td><td class='left'>%s</td></tr>" % (
            E(lab), "".join("<td>%.0f%%</td>" % (100 * shares[key][k]) for k, _ in SCORES), E(means), E(forsch)))
    P.append("</table><p>Spearman correlation of each score with the layout's properties, over the %d layouts:</p><table><tr><th>Property</th>%s<th>Range</th></tr>"
             % (len(part_b), "".join("<th>%s</th>" % E(lab) for _, lab in SCORES)))
    for n, lab in numeric:
        values = [r[n] for r in part_b]
        P.append("<tr><td>%s</td>%s<td>%.4g to %.4g</td></tr>" % (E(lab), "".join("<td>%+.2f</td>" % correlations[k][n] for k, _ in SCORES), min(values), max(values)))
    P.append("</table>")
    if expected:
        both, base = expected
        extra = [r["extra"] for r in part_b]
        P.append("<h3>Described, not predicted: what the assignment does not account for</h3><p>The Linear peak each layout would have if it "
                 "followed from its direction error and its pairs in contact alone, at the rates of <code>../contact-test/</code> (%+.3f points per "
                 "degree, %+.4f per pair lost), starting from the NYU start with full-size hexagons (%.2f%%). The rest is what the grid adds.</p>"
                 "<table><tr><th></th><th>Linear peak (%%)</th><th>Expected from the assignment (%%)</th><th>Rest (points)</th></tr>"
                 "<tr><td>Mean over the %d layouts</td><td>%.2f</td><td>%.2f</td><td>%+.2f</td></tr>"
                 "<tr><td>Lowest to highest</td><td>%.2f to %.2f</td><td>%.2f to %.2f</td><td>%+.2f to %+.2f</td></tr></table>"
                 % (both[1], both[2], base[K], len(part_b), statistics.fmean(peaks), statistics.fmean(r["expected"] for r in part_b), statistics.fmean(extra),
                    min(peaks), max(peaks), min(r["expected"] for r in part_b), max(r["expected"] for r in part_b), min(extra), max(extra)))
        P.append("<table><tr><th>Transform</th><th>Layouts</th><th>Hex step</th><th>Linear peak (%)</th><th>Expected (%)</th><th>Rest (points)</th></tr>")
        for t in by_setting["transform"]:
            g = [r for r in part_b if r["transform"] == t]
            P.append("<tr><td>%s</td><td>%d</td><td>%.2f</td><td>%.2f</td><td>%.2f</td><td>%+.2f</td></tr>" % (
                t, len(g), statistics.fmean(r["step"] for r in g), statistics.fmean(r[K] for r in g), statistics.fmean(r["expected"] for r in g), statistics.fmean(r["extra"] for r in g)))
        P.append("</table>")
    P.append("<h2>Limits</h2><ul><li>Part A has two starts, and one layout per variant.</li><li>Part B is Noise 0 only, and Smooth 40 with Transform 1 "
             "gave no layout.</li><li>In Part B the grid and the assignment change together; the last table separates them only as far as the "
             "rates of the contact test hold on other grids.</li><li>The overlap is a raster estimate, so changes of a few hundredths of a point are within its precision.</li></ul>")
    P.append("<p class='muted'>Checks: direction error of make_grid_layouts.cjs and dir_mean of evaluate_layouts.py differ by at most %.1e degrees; "
             "pairs in contact and pairs_kept differ in %d layouts.</p>" % (worst_dir, count_mismatch))
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "grid_test.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    print("NYU grid at Noise 0: Linear peak up to %.2f%%" % nyu_top)
    print("Part A (changes from 'same'):")
    for s in starts:
        for r in part_a:
            if r["start"] == s:
                print("   %-22s size %.3f dir %5.1f contacts %d | lin peak %6.2f (%+.2f) mean %+.2f | forsch peak %6.2f (%+.2f) mean %+.2f | crossing %d/%d area %.3f" % (
                    r["id"], r["radius_ratio"], r["direction"], r["contacts"], r[K], r["d_" + K], r["d_linear_mean"], r["forsch_peak"], r["d_forsch_peak"],
                    r["d_forsch_mean"], r["linear_crossing"], r["forsch_crossing"], r["area_change"]))
    print("   nyu-n0-t1-same %.3f against the stored %.3f" % (get("nyu-n0-t1", "same"), stored))
    print("Part B (%d layouts): Linear peak %.2f to %.2f (mean %.2f), Forsch peak %.2f to %.2f" % (
        len(part_b), min(peaks), max(peaks), statistics.fmean(peaks), min(r["forsch_peak"] for r in part_b), max(r["forsch_peak"] for r in part_b)))
    for key, lab in SETTINGS:
        print("   %-10s share of variance: %s | mean Linear peak: %s" % (lab, " ".join("%s %.0f%%" % (k, 100 * shares[key][k]) for k, _ in SCORES),
              ", ".join("%s %.2f" % (v, statistics.fmean(r[K] for r in part_b if r[key] == v)) for v in by_setting[key])))
    for n, lab in numeric:
        print("   Spearman with %-20s %s" % (lab, " ".join("%s %+.2f" % (k, correlations[k][n]) for k, _ in SCORES)))
    if expected:
        print("   expected from the assignment (%+.3f/deg, %+.4f/pair, from %.2f%%): mean rest %+.2f, %+.2f to %+.2f" % (
            expected[0][1], expected[0][2], expected[1][K], statistics.fmean(r["extra"] for r in part_b), min(r["extra"] for r in part_b), max(r["extra"] for r in part_b)))
        for t in by_setting["transform"]:
            g = [r for r in part_b if r["transform"] == t]
            print("      transform %-4s step %.2f lin peak %.2f expected %.2f rest %+.2f" % (t, statistics.fmean(r["step"] for r in g), statistics.fmean(r[K] for r in g),
                  statistics.fmean(r["expected"] for r in g), statistics.fmean(r["extra"] for r in g)))
    for text, ok, seen in checks:
        print("%s  %s  [%s]" % ("HELD  " if ok else "FAILED", text, seen))
    print("checks: max |dir_mean - manifest| %.2e, contact count mismatches %d" % (worst_dir, count_mismatch))


if __name__ == "__main__":
    main()
