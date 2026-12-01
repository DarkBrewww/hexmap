#!/usr/bin/env python3
# Swap test analysis: when swaps change direction error, does the morph overlap change with it?
#
#   python experiments/swap-test/analyze_swaps.py
#
# Needs swaps_manifest.csv (make_swaps.cjs), swaps_morph.csv (evidence/morph_scores.cjs) and
# swaps-metrics/layout_metrics.csv (evidence/evaluate_layouts.py). The direction error of the manifest
# is checked against dir_mean of evaluate_layouts.py.
#
# Every change is measured from the layout the run started from. Fixed in advance:
#   - per arm and start, the change of overlap at the run's last checkpoint (mean over the seeds)
#   - over all swap layouts, the least-squares slope of the overlap change on the direction-error change,
#     alone and with the changes of mean movement and of adjacency held fixed
# Added after those results were seen, and marked so in the report: which other layout metric's change
# tracks the overlap change, over all swap layouts and inside the two lower arms.
# Writes results/swap_results.csv, results/arm_summary.csv and results/swap_test.html.
import csv, html, importlib.util, os, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location("analyze", os.path.join(ROOT, "experiments", "fixed-grid-overlap", "analyze.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
OUT = os.path.join(HERE, "results")

ARMS = ["lower", "lower-same", "raise", "random"]
ARM_LABEL = {"lower": "Lower direction error", "lower-same": "Lower, movement held",
             "raise": "Raise direction error", "random": "Random swaps"}
# lower and lower-same share a hue; lower-same is drawn hollow and dashed.
ARM_MARK = {"lower": ("s1", "l1"), "lower-same": ("s1h", "l1 dash"), "raise": ("s2", "l2"), "random": ("s3", "l3")}
MEASURES = [("linear_peak", "Linear overlap, peak"), ("linear_mean", "Linear overlap, mean over frames"),
            ("forsch_peak", "Forsch overlap, peak"), ("forsch_mean", "Forsch overlap, mean over frames")]
# Columns of evaluate_layouts.py used after the planned results were seen (the exploratory section).
EXTRA = ["pairs_kept", "dir_over_90", "dir_p90", "ortho_15_mean", "deform_15_mean"]
EXTRA_LABEL = {"direction": "Direction error, mean", "dir_p90": "Direction error, 90th percentile",
               "dir_over_90": "Neighbour pairs turned more than 90 deg", "pairs_kept": "Map neighbour pairs still touching",
               "ortho_15_mean": "OrthoOrder-15", "deform_15_mean": "Deform-15", "movement": "Mean movement"}
EXTRA_STYLE = """
svg .s1h { fill: var(--surface-1); stroke: var(--series-1); stroke-width: 2; }
svg .l1, svg .l2, svg .l3 { fill: none; stroke-width: 2; } svg .l1 { stroke: var(--series-1); }
svg .l2 { stroke: var(--series-2); } svg .l3 { stroke: var(--series-3); } svg .dash { stroke-dasharray: 5 4; }
svg .fit { stroke: var(--text-muted); stroke-width: 1.5; stroke-dasharray: 4 3; fill: none; }
.legend span.hollow::before { background: transparent; border: 2px solid var(--c); width: 6px; height: 6px; }
td.neg { color: var(--series-1); } td.pos { color: var(--series-2); }
.figs.three figure { flex: 1 1 280px; max-width: 320px; } .figs.two figure { flex: 1 1 420px; max-width: 480px; }
table.arms td:nth-child(2), table.arms th:nth-child(2) { text-align: left; white-space: nowrap; }
"""


def load_morph(path):
    frames = defaultdict(list)
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            frames[(r["layout"], r["method"])].append(float(r["overlap_pct"]))
    out = defaultdict(dict)
    for (layout, method), values in frames.items():
        out[layout][method + "_peak"] = max(values)
        out[layout][method + "_mean"] = statistics.fmean(values)
    return out


def ols(columns, y):
    # Least squares with an intercept; returns [intercept, slope per column].
    X = [[1.0] + [c[i] for c in columns] for i in range(len(y))]
    k = len(X[0])
    M = [[sum(row[a] * row[b] for row in X) for b in range(k)] + [sum(row[a] * v for row, v in zip(X, y))] for a in range(k)]
    for col in range(k):
        pivot = max(range(col, k), key=lambda r: abs(M[r][col]))
        M[col], M[pivot] = M[pivot], M[col]
        for r in range(k):
            if r != col:
                f = M[r][col] / M[col][col]
                M[r] = [a - f * b for a, b in zip(M[r], M[col])]
    return [M[i][k] / M[i][i] for i in range(k)]


def lines_panel(title, runs, steps, y0, y1):
    # runs: arm -> {swaps: [values over seeds]}
    W, H, L, R, T, B = 320, 260, 44, 92, 28, 40
    yt = A.nice_ticks(y0, y1)
    y0, y1 = yt[0], yt[-1]
    sx = lambda v: L + v / steps[-1] * (W - L - R)
    sy = lambda v: H - B - (v - y0) / (y1 - y0) * (H - T - B)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, html.escape(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, html.escape(title)))
    for t in yt:
        s.append('<line class="grid" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, sy(t), sy(t)))
        s.append('<text x="%g" y="%g" text-anchor="end">%s</text>' % (L - 6, sy(t) + 4, A.fmt(t)))
    for t in steps:
        s.append('<text x="%g" y="%g" text-anchor="middle">%d</text>' % (sx(t), H - B + 16, t))
    s.append('<line class="axis" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, H - B, H - B))
    s.append('<text x="%g" y="%g" text-anchor="middle">Swaps</text>' % ((L + W - R) / 2, H - 6))
    ends = []
    for arm in ARMS:
        if arm not in runs:
            continue
        mark, line = ARM_MARK[arm]
        pts = [(k, statistics.fmean(v)) for k, v in sorted(runs[arm].items())]
        s.append('<polyline class="%s" points="%s"/>' % (line, " ".join("%g,%g" % (sx(k), sy(v)) for k, v in pts)))
        for k, v in pts:
            seeds = ", ".join("%.2f" % x for x in runs[arm][k])
            tip = "%s\n%d swaps: %.2f%% (seeds %s)" % (ARM_LABEL[arm], k, v, seeds)
            s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="9"/>'
                     '<circle class="%s" cx="%g" cy="%g" r="4"/></g>' % (html.escape(tip), sx(k), sy(v), mark, sx(k), sy(v)))
        ends.append([sy(pts[-1][1]), arm])
    # Direct labels to the right of the plot, at the height of each line's last point, pushed apart so they do not
    # collide and kept above the x axis.
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 12)
    shift = max(0, ends[-1][0] - (H - B - 4)) if ends else 0
    for y, arm in ends:
        s.append('<text x="%g" y="%g">%s</text>' % (W - R + 6, y - shift + 4, html.escape(ARM_LABEL[arm].replace(" direction error", ""))))
    s.append("</svg>")
    return "".join(s)


def scatter(points, xlabel, ylabel, title, fit):
    # points: (x, y, arm, name)
    W, H, L, R, T, B = 460, 320, 52, 16, 28, 44
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    xt, yt = A.nice_ticks(min(xs), max(xs)), A.nice_ticks(min(ys), max(ys))
    x0, x1, y0, y1 = xt[0], xt[-1], yt[0], yt[-1]
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    sy = lambda v: H - B - (v - y0) / (y1 - y0) * (H - T - B)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, html.escape(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, html.escape(title)))
    for t in yt:
        s.append('<line class="%s" x1="%g" x2="%g" y1="%g" y2="%g"/>' % ("zero" if t == 0 else "grid", L, W - R, sy(t), sy(t)))
        s.append('<text x="%g" y="%g" text-anchor="end">%s</text>' % (L - 6, sy(t) + 4, A.fmt(t) if t else "0"))
    for t in xt:
        if t == 0:
            s.append('<line class="zero" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (sx(0), sx(0), T, H - B))
        s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % (sx(t), H - B + 16, A.fmt(t) if t else "0"))
    s.append('<line class="axis" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, H - B, H - B))
    s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % ((L + W - R) / 2, H - 6, html.escape(xlabel)))
    s.append('<text transform="translate(12,%g) rotate(-90)" text-anchor="middle">%s</text>' % ((T + H - B) / 2, html.escape(ylabel)))
    a, b = fit
    s.append('<line class="fit" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (sx(x0), sx(x1), sy(a + b * x0), sy(a + b * x1)))
    for arm in ARMS:
        for x, y, arm_, name in points:
            if arm_ != arm:
                continue
            tip = "%s\n%s\n%s: %+.2f\n%s: %+.2f" % (name, ARM_LABEL[arm], xlabel, x, ylabel, y)
            s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="8"/>'
                     '<circle class="%s" cx="%g" cy="%g" r="4"/></g>' % (html.escape(tip), sx(x), sy(y), ARM_MARK[arm][0], sx(x), sy(y)))
    s.append("</svg>")
    return "".join(s)


def legend():
    color = {"lower": "--series-1", "lower-same": "--series-1", "raise": "--series-2", "random": "--series-3"}
    return '<div class="legend">%s</div>' % "".join(
        '<span%s style="--c: var(%s)">%s</span>' % (' class="hollow"' if arm == "lower-same" else "", color[arm], ARM_LABEL[arm])
        for arm in ARMS)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(HERE, "swaps_manifest.csv"), newline="", encoding="utf-8") as fh:
        manifest = list(csv.DictReader(fh))
    morph = load_morph(os.path.join(HERE, "swaps_morph.csv"))
    metrics_path = os.path.join(HERE, "swaps-metrics", "layout_metrics.csv")
    if not os.path.exists(metrics_path):
        sys.exit("run evidence/evaluate_layouts.py first (see README.md): no " + metrics_path)
    with open(metrics_path, newline="", encoding="utf-8") as fh:
        metrics = {r["layout"]: r for r in csv.DictReader(fh)}

    rows, worst_dir = [], 0.0
    for m in manifest:
        r = {"id": m["id"], "start": m["start"], "label": m["start_label"], "arm": m["arm"], "seed": int(m["seed"]),
             "swaps": int(m["swaps"]), "direction": float(m["direction_error"]), "movement": float(m["movement"]),
             "adjacency": float(m["adjacency"]), "changed": int(m["changed_districts"])}
        if r["id"] not in morph:
            sys.exit("no morph scores for " + r["id"])
        r.update(morph[r["id"]])
        e = metrics[r["id"]]
        worst_dir = max(worst_dir, abs(float(e["dir_mean"]) - r["direction"]))
        for k in EXTRA:
            r[k] = float(e[k])
        rows.append(r)
    keys = ["direction", "movement", "adjacency"] + EXTRA + [k for k, _ in MEASURES]
    first = {r["start"]: r for r in rows if r["arm"] == "start"}
    for r in rows:
        for k in keys:
            r["d_" + k] = r[k] - first[r["start"]][k]
    starts = list(first)
    swap_rows = [r for r in rows if r["arm"] != "start"]
    steps = sorted({r["swaps"] for r in swap_rows})

    with open(os.path.join(OUT, "swap_results.csv"), "w", newline="", encoding="utf-8") as fh:
        cols = ["id", "start", "label", "arm", "seed", "swaps", "changed"] + keys + ["d_" + k for k in keys]
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([("%.5g" % r[c]) if isinstance(r[c], float) else r[c] for c in cols])

    groups = defaultdict(list)
    for r in swap_rows:
        groups[(r["start"], r["arm"], r["swaps"])].append(r)
    with open(os.path.join(OUT, "arm_summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["start", "label", "arm", "swaps", "seeds"] + ["d_" + k + "_mean" for k in keys])
        for (start, arm, k), g in sorted(groups.items(), key=lambda kv: (starts.index(kv[0][0]), ARMS.index(kv[0][1]), kv[0][2])):
            w.writerow([start, first[start]["label"], arm, k, len(g)] + ["%.5g" % statistics.fmean(r["d_" + c] for r in g) for c in keys])

    # Last checkpoint of every run.
    last = {}
    for r in swap_rows:
        key = (r["start"], r["arm"], r["seed"])
        if key not in last or r["swaps"] > last[key]["swaps"]:
            last[key] = r

    # Slopes over all swap layouts.
    slopes = {}
    for k, _ in MEASURES:
        y = [r["d_" + k] for r in swap_rows]
        d = [r["d_direction"] for r in swap_rows]
        alone = ols([d], y)
        held = ols([d, [r["d_movement"] for r in swap_rows], [r["d_adjacency"] for r in swap_rows]], y)
        slopes[k] = {"alone": alone, "held": held, "r": A.pearson(d, y),
                     "by_arm": {arm: ols([[r["d_direction"] for r in swap_rows if r["arm"] == arm]],
                                         [r["d_" + k] for r in swap_rows if r["arm"] == arm])[1] for arm in ARMS}}

    E = html.escape
    P = ['<!doctype html><html lang="en"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width, initial-scale=1">'
         '<title>Direction Error Swap Test</title><style>%s%s</style></head><body><div class="viz-root">' % (A.STYLE, EXTRA_STYLE)]
    P.append('<h1>Swap test: does direction error drive morph overlap?</h1><p class="muted">Generated by '
             'experiments/swap-test/analyze_swaps.py from %d layouts made by make_swaps.cjs and scored on the morph page '
             'by evidence/morph_scores.cjs.</p>' % len(rows))
    P.append("<h2>Question</h2><p>Across the fixed-grid candidates, layouts with more direction error had more morph "
             "overlap. That is a correlation. Here the assignment is changed on purpose: two districts in touching cells "
             "swap cells, the grid stays the same, and direction error is pushed down or up. If direction error causes the "
             "overlap, the overlap should go down when it is lowered and up when it is raised.</p>")
    P.append("<h2>Set-up</h2><p>Three starting layouts from experiments/fixed-grid-overlap, all on the 436 NYU cells:</p>"
             "<table><tr><th>Start</th><th>Layout</th><th>Direction error (deg)</th><th>Mean movement (steps)</th>"
             "<th>Linear peak (%)</th><th>Linear mean (%)</th><th>Forsch peak (%)</th><th>Forsch mean (%)</th></tr>")
    for s in starts:
        f = first[s]
        P.append("<tr><td>%s</td><td>%s</td><td>%.2f</td><td>%.3f</td><td>%.2f</td><td>%.2f</td><td>%.2f</td><td>%.2f</td></tr>"
                 % (E(f["label"]), E(s), f["direction"], f["movement"], f["linear_peak"], f["linear_mean"], f["forsch_peak"], f["forsch_mean"]))
    P.append("</table><p>From each start, four arms of swaps, each with seeds %s, scored after %s swaps:</p><ul>"
             "<li><b>Lower direction error</b>: each swap is drawn from the 5 swaps that lower direction error most.</li>"
             "<li><b>Lower, movement held</b>: the same, but only swaps that keep mean movement (centroid to cell) within "
             "0.002 steps of the start. It separates direction error from movement.</li>"
             "<li><b>Raise direction error</b>: drawn from the 5 swaps that raise it most.</li>"
             "<li><b>Random swaps</b>: any two touching cells. It shows what a swap does with no aim.</li></ul>"
             % (", ".join(sorted({str(r["seed"]) for r in swap_rows})), ", ".join(map(str, steps))))
    stopped = sorted({(k[0], k[1]) for k, v in last.items() if v["swaps"] < steps[-1]})
    for s_, arm in stopped:
        reached = sorted({v["swaps"] for k, v in last.items() if k[0] == s_ and k[1] == arm})
        P.append("<p>On the %s start, %s ran out of allowed swaps before %d (make_swaps.cjs prints where), so its last "
                 "checkpoint there is %s swaps.</p>" % (first[s_]["label"], ARM_LABEL[arm].lower(), steps[-1], " or ".join(map(str, reached))))
    P.append("<p>Check: direction error here and dir_mean from evidence/evaluate_layouts.py differ by at most %.1e "
             "degrees over all layouts.</p>" % worst_dir if worst_dir else "<p>Check: direction error here and dir_mean from "
             "evidence/evaluate_layouts.py agree for every layout.</p>")

    P.append("<h2>Change at the last checkpoint</h2><p>Change from the start, mean over the seeds (hover a cell for "
             "each seed). Direction error in degrees, movement in reference steps, adjacency as the share of map "
             "neighbours lost, then two counts from evaluate_layouts.py: map-neighbour pairs whose cells still touch, and "
             "pairs turned more than 90 degrees. Overlap in percentage points.</p><table class='arms'><tr><th>Start</th><th>Arm</th>"
             "<th>Swaps</th><th>Direction</th><th>Movement</th><th>Adjacency</th><th>Pairs touching</th>"
             "<th>Pairs over 90 deg</th>%s</tr>" % "".join("<th>%s</th>" % E(lab) for _, lab in MEASURES))
    for s in starts:
        for arm in ARMS:
            runs = [v for k, v in last.items() if k[0] == s and k[1] == arm]
            if not runs:
                continue
            cells = []
            for k in ["direction", "movement", "adjacency", "pairs_kept", "dir_over_90"] + [k for k, _ in MEASURES]:
                vals = [r["d_" + k] for r in runs]
                fmt = "%+.3f" if k in ("movement", "adjacency") else "%+.1f" if k in ("pairs_kept", "dir_over_90") else "%+.2f"
                mean = statistics.fmean(vals)
                cls = (' class="neg"' if mean < 0 else ' class="pos"') if k in dict(MEASURES) else ""
                cells.append('<td%s title="seeds: %s">%s</td>' % (cls, ", ".join(fmt % v for v in vals), fmt % mean))
            P.append("<tr><td>%s</td><td>%s</td><td>%s</td>%s</tr>" % (E(first[s]["label"]), E(ARM_LABEL[arm]),
                     "/".join(str(n) for n in sorted({r["swaps"] for r in runs})), "".join(cells)))
    P.append("</table>")

    P.append("<h2>Overlap as the swaps go on</h2>" + legend())
    for k, lab in MEASURES[:2]:
        lo = min(r[k] for r in rows)
        hi = max(r[k] for r in rows)
        P.append('<div class="figs three">')
        for s in starts:
            runs = defaultdict(lambda: defaultdict(list))
            for r in rows:
                if r["start"] != s:
                    continue
                arms = ARMS if r["arm"] == "start" else [r["arm"]]
                for arm in arms:
                    runs[arm][r["swaps"]].append(r[k])
            P.append("<figure>%s</figure>" % lines_panel("%s start: %s (%%)" % (first[s]["label"].capitalize(), lab), runs, [0] + steps, lo, hi))
        P.append("</div>")

    P.append("<h2>Overlap change against direction-error change</h2><p>Every swap layout, all three starts. The dashed "
             "line is the least-squares fit over all of them.</p>" + legend() + '<div class="figs two">')
    for k, lab in MEASURES:
        pts = [(r["d_direction"], r["d_" + k], r["arm"], r["id"]) for r in swap_rows]
        P.append("<figure>%s<figcaption>%s: %+.2f points per 10 degrees, Pearson r %.2f.</figcaption></figure>"
                 % (scatter(pts, "Change of direction error (deg)", "Change of overlap (points)", lab, slopes[k]["alone"][:2]),
                    E(lab), 10 * slopes[k]["alone"][1], slopes[k]["r"]))
    P.append("</div>")

    P.append("<h2>Overlap per 10 degrees of direction error</h2><p>Least-squares slope of the overlap change on the "
             "direction-error change, in percentage points per 10 degrees. \"Held\" also fits the changes of mean "
             "movement and adjacency, so the slope is for direction error with those two fixed. The arm columns fit each "
             "arm alone; if direction error drives the overlap, they should agree. They pool the three starts, so they "
             "hide where one start goes the other way; the table of changes above shows that.</p><table><tr><th>Overlap</th>"
             "<th>All, alone</th><th>All, held</th>%s</tr>" % "".join("<th>%s</th>" % E(ARM_LABEL[a]) for a in ARMS))
    for k, lab in MEASURES:
        sl = slopes[k]
        P.append("<tr><td>%s</td><td>%+.2f</td><td>%+.2f</td>%s</tr>" % (E(lab), 10 * sl["alone"][1], 10 * sl["held"][1],
                 "".join("<td>%+.2f</td>" % (10 * sl["by_arm"][a]) for a in ARMS)))
    P.append("</table>")
    # Exploratory: which change tracks the overlap change? Added after the planned results were seen.
    lower_rows = [r for r in swap_rows if r["arm"] in ("lower", "lower-same")]
    good = [v for k, v in last.items() if k[0] == starts[0] and k[1] == "lower"]
    P.append("<h2>Added after the results: what else changed</h2><p><b>This section was not planned.</b> It was added "
             "because on the %s start the lower arm lowered mean direction error and raised the overlap. There, after %d "
             "swaps, map-neighbour pairs still touching changed by %+.1f and pairs turned more than 90 degrees by %+.1f "
             "(mean over seeds): the swaps fixed many small angles but separated neighbours and turned a few pairs past "
             "90 degrees. Below, the change of each metric against the change of overlap, as Pearson r.</p>"
             "<table><tr><th>Change of</th><th>Linear peak, all</th><th>Linear peak, lower arms</th>"
             "<th>Linear mean, all</th><th>Linear mean, lower arms</th></tr>"
             % (first[starts[0]]["label"], max(r["swaps"] for r in good), statistics.fmean(r["d_pairs_kept"] for r in good),
                statistics.fmean(r["d_dir_over_90"] for r in good)))
    for k in ["direction", "dir_p90", "dir_over_90", "pairs_kept", "ortho_15_mean", "deform_15_mean", "movement"]:
        cells = []
        for m in ("linear_peak", "linear_mean"):
            for group in (swap_rows, lower_rows):
                cells.append("<td>%+.2f</td>" % A.pearson([r["d_" + k] for r in group], [r["d_" + m] for r in group]))
        P.append("<tr><td>%s</td>%s</tr>" % (E(EXTRA_LABEL[k]), "".join(cells)))
    P.append("</table><p>All: %d swap layouts. Lower arms: the %d layouts of the two lower arms, where mean direction "
             "error and the overlap can move apart. Least-squares fits of the Linear peak change over all swap layouts:</p>"
             "<table><tr><th>Fitted on</th><th>R squared</th><th>Per 10 deg of mean error</th><th>Per 10 pairs over 90 deg</th></tr>"
             % (len(swap_rows), len(lower_rows)))
    y = [r["d_linear_peak"] for r in swap_rows]
    for names in (["direction"], ["dir_over_90"], ["direction", "dir_over_90"]):
        cols = [[r["d_" + k] for r in swap_rows] for k in names]
        b = ols(cols, y)
        fitted = [b[0] + sum(bk * c[i] for bk, c in zip(b[1:], cols)) for i in range(len(y))]
        my = statistics.fmean(y)
        r2 = 1 - sum((a - f) ** 2 for a, f in zip(y, fitted)) / sum((a - my) ** 2 for a in y)
        coef = dict(zip(names, b[1:]))
        P.append("<tr><td>%s</td><td>%.3f</td><td>%s</td><td>%s</td></tr>" % (
            E(" + ".join(EXTRA_LABEL[k] for k in names)), r2,
            "%+.2f" % (10 * coef["direction"]) if "direction" in coef else "&ndash;",
            "%+.2f" % (10 * coef["dir_over_90"]) if "dir_over_90" in coef else "&ndash;"))
    P.append("</table>")
    # The same slope inside every start and arm: a cause should give the same sign everywhere.
    P.append("<p>Slope of the Linear peak change inside each start and arm (its 12 or 9 layouts), per 10 degrees of "
             "mean direction error and per 10 pairs turned more than 90 degrees:</p><table class='arms'><tr><th>Start</th>"
             "<th>Measured by</th>%s</tr>" % "".join("<th>%s</th>" % E(ARM_LABEL[a]) for a in ARMS))
    for s in starts:
        for k in ("direction", "dir_over_90"):
            cells = []
            for arm in ARMS:
                g = [r for r in swap_rows if r["start"] == s and r["arm"] == arm]
                b = ols([[r["d_" + k] for r in g]], [r["d_linear_peak"] for r in g])[1]
                cells.append('<td class="%s">%+.2f</td>' % ("neg" if b < 0 else "pos", 10 * b))
            P.append("<tr><td>%s</td><td>%s</td>%s</tr>" % (E(first[s]["label"]), E(EXTRA_LABEL[k]), "".join(cells)))
    P.append("</table>")
    pts =[(r["d_dir_over_90"], r["d_linear_peak"], r["arm"], r["id"]) for r in swap_rows]
    fit = ols([[p[0] for p in pts]], [p[1] for p in pts])
    P.append(legend() + '<div class="figs"><figure>%s<figcaption>Every swap layout. Pearson r %.2f.</figcaption></figure></div>'
             % (scatter(pts, "Change of pairs over 90 deg", "Change of overlap (points)", "Linear overlap, peak", fit),
                A.pearson([p[0] for p in pts], [p[1] for p in pts])))
    P.append("<p>Read with care: the 90-degree count was chosen after seeing these runs, from the columns "
             "evaluate_layouts.py already writes. It needs its own test with swaps that change one of the two while the "
             "other is held.</p>")

    P.append("<h2>Limits</h2><ul><li>Checkpoints of one run are not independent: the 80-swap layout contains the "
             "40-swap one. The slopes describe these runs; they are not tests with a p-value.</li>"
             "<li>A swap that lowers direction error also tends to bring map neighbours back next to each other, so "
             "adjacency moves with direction error. The held slope fits it, but the two are close to collinear in the "
             "lower arms.</li><li>Three starts on one fixed grid, one generator.</li></ul>")
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "swap_test.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    for s in starts:
        f = first[s]
        print("%-18s %-6s dir %.2f  lin peak %.2f mean %.2f  forsch peak %.2f mean %.2f" %
              (s, f["label"], f["direction"], f["linear_peak"], f["linear_mean"], f["forsch_peak"], f["forsch_mean"]))
        for arm in ARMS:
            runs = [v for k, v in last.items() if k[0] == s and k[1] == arm]
            print("   %-10s swaps %-6s d_dir %+6.2f d_move %+.3f d_adj %+.3f | lin peak %+.2f mean %+.2f | forsch peak %+.2f mean %+.2f" % (
                arm, "/".join(str(n) for n in sorted({r["swaps"] for r in runs})),
                *[statistics.fmean(r["d_" + c] for r in runs) for c in ("direction", "movement", "adjacency", "linear_peak", "linear_mean", "forsch_peak", "forsch_mean")]))
    for k, _ in MEASURES:
        sl = slopes[k]
        print("%-12s per 10 deg: alone %+.2f (r %.2f)  held %+.2f  by arm %s" % (k, 10 * sl["alone"][1], sl["r"], 10 * sl["held"][1],
              " ".join("%s %+.2f" % (a, 10 * sl["by_arm"][a]) for a in ARMS)))
    print("max |dir_mean - manifest direction| %.2e" % worst_dir)


if __name__ == "__main__":
    main()
