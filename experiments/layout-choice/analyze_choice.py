#!/usr/bin/env python3
# Can the layout metrics pick one best layout? An analysis of scores that are already stored:
# no layout is generated or scored here.
#
#   python experiments/layout-choice/analyze_choice.py
#
# Reads
#   ../fixed-grid-overlap/results/candidates_table.csv            126 district layouts on the NYU grid
#   ../fixed-grid-overlap/candidates*-metrics/layout_metrics.csv  their roughness and morph scores, and the NYU map
#   ../swap-test/swaps-metrics, held-metrics/layout_metrics.csv   district swap layouts on the same grid
#   ../../evidence/layout_metrics.csv                             7 district layouts on 5 grids
#   ../county-direction/results/county_layouts.csv, metrics/layout_metrics.csv, county_morph.csv
#                                                                 11 county layouts and the county swap layouts
# Writes results/layout_choice.html and the tables behind it. Standard library only.
# Nothing here tests a prediction: a first look at four metrics of the 126 layouts came before it.
import csv, html, importlib.util, os, random, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
ROOT = os.path.dirname(EXP)
spec = importlib.util.spec_from_file_location("analyze_fixed_grid", os.path.join(EXP, "fixed-grid-overlap", "analyze.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
OUT = os.path.join(HERE, "results")
E = html.escape
DRAWS, SEED = 20000, 1

# (column, label, short label, +1 if higher is better, -1 if lower is better)
# The five terms of the weighted ranking score, as evidence/evaluate_layouts.py measures them.
SCORE = [
    ("loc_mean", "Location (hex steps)", "Location", -1),
    ("pairs_kept", "Neighbour pairs kept", "Pairs kept", +1),
    ("dir_mean", "Direction error (degrees)", "Direction", -1),
    ("roughness", "Roughness", "Roughness", -1),
    ("states_split", "States split", "States split", -1),
]
# The other headline layout metrics of evidence/layout_metrics_summary.md.
MORE = [
    ("false_pairs", "False neighbour pairs", "False pairs", -1),
    ("deform_15_mean", "Deform-15", "Deform-15", -1),
    ("deform_all_mean", "Deform-all", "Deform-all", -1),
    ("ortho_15_mean", "OrthoOrder-15", "Ortho-15", -1),
    ("ortho_all_mean", "OrthoOrder-all", "Ortho-all", -1),
    ("shape_iou", "Shape IoU", "Shape IoU", +1),
    ("state_borders_kept", "State borders kept", "Borders kept", +1),
]
LABEL = {c: l for c, l, _, _ in SCORE + MORE}
SHORT = {c: s for c, _, s, _ in SCORE + MORE}
BETTER = {c: b for c, _, _, b in SCORE + MORE}
SCORE_COLS = [c for c, _, _, _ in SCORE]
HEADLINE_COLS = [c for c, _, _, _ in SCORE + MORE]
DIGITS = {"loc_mean": 2, "pairs_kept": 0, "dir_mean": 1, "roughness": 2, "states_split": 0}
# The generator's own terms, as the ranking page scores them. Lower is better for each.
OWN = [("original_movement", "Original movement"), ("adjacency", "Adjacency"), ("angle", "Orientation"), ("states_split", "States split")]
BETTER.update({c: -1 for c, _ in OWN})

STYLE = A.STYLE + """
.viz-root { --div-pos: #2a78d6; --div-neg: #e34948; --div-mid: #f0efec; --context: #b9b7b0; }
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root { --div-pos: #3987e5; --div-neg: #e66767; --div-mid: #383835; --context: #55534d; }
}
:root[data-theme="dark"] .viz-root { --div-pos: #3987e5; --div-neg: #e66767; --div-mid: #383835; --context: #55534d; }
h3 { font-size: 15px; margin: 20px 0 6px; }
table.heat td { text-align: center; color: var(--text-primary); border-bottom: 2px solid var(--surface-1);
  border-right: 2px solid var(--surface-1); min-width: 44px; }
table.heat th { font-weight: 500; font-size: 12px; } table.heat td.self { background: transparent; }
table.heat td:first-child { text-align: left; color: var(--text-secondary); white-space: nowrap; }
td.bar { text-align: left; white-space: nowrap; }
td.bar span { display: inline-block; height: 8px; border-radius: 0 4px 4px 0; background: var(--series-1); margin-right: 6px; }
td.best { font-weight: 700; color: var(--text-primary); } td.left, th.left { text-align: left; }
svg .ctx { fill: var(--context); stroke: var(--surface-1); stroke-width: 2; }
svg .range { stroke: var(--series-1); stroke-width: 2; } svg .ctxline { stroke: var(--context); stroke-width: 2; }
.legend span.ctx { --c: var(--context); }
.swatch { display: inline-block; width: 22px; height: 10px; vertical-align: -1px; margin: 0 4px 0 10px; }
.swatch:first-child { margin-left: 0; }
"""


# ---------------------------------------------------------------- data
def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def numbers(row):
    out = {}
    for key, value in row.items():
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            out[key] = value
    return out


def fixed_grid_metrics():
    out = {}
    for folder in ("fixed-grid-overlap/candidates-metrics", "fixed-grid-overlap/candidates_extended-metrics",
                   "swap-test/swaps-metrics", "swap-test/held-metrics"):
        for r in read(os.path.join(EXP, folder, "layout_metrics.csv")):
            out.setdefault(r["layout"], numbers(r))
    return out


def load_fixed(metrics):
    rows = []
    for r in read(os.path.join(EXP, "fixed-grid-overlap", "results", "candidates_table.csv")):
        row = numbers(r)
        row["roughness"] = metrics[r["layout"]]["roughness"]
        rows.append(row)
    return rows


def load_county():
    folder = os.path.join(EXP, "county-direction")
    metrics = {r["layout"]: numbers(r) for r in read(os.path.join(folder, "metrics", "layout_metrics.csv"))}
    rows = []
    for r in read(os.path.join(folder, "results", "county_layouts.csv")):
        row = dict(metrics[r["id"] if r["id"] in metrics else r["id"] + "-start"])
        row.update(layout=r["id"], linear_overlap_peak=float(r["linear_peak"]), forsch_overlap_peak=float(r["forsch_peak"]))
        rows.append(row)
    return rows


def county_morph():
    # layout -> method -> (overlap peak, self-crossing peak, area change mean)
    frames = defaultdict(list)
    for r in read(os.path.join(EXP, "county-direction", "county_morph.csv")):
        frames[(r["layout"], r["method"])].append((float(r["overlap_pct"]), int(r["self_crossing_districts"]), float(r["area_change_rate"])))
    out = defaultdict(dict)
    for (layout, method), f in frames.items():
        out[layout][method] = (max(x[0] for x in f), max(x[1] for x in f), statistics.fmean(x[2] for x in f))
    return out


# ---------------------------------------------------------------- choosing
def varying(rows, cols):
    return [c for c in cols if len({r[c] for r in rows}) > 1]


def pareto(rows, cols):
    # Indices of the layouts that no other layout matches or beats on every column and beats on one.
    bad = [[-BETTER[c] * r[c] for c in cols] for r in rows]
    return [i for i, x in enumerate(bad)
            if not any(j != i and all(u <= v for u, v in zip(y, x)) and any(u < v for u, v in zip(y, x)) for j, y in enumerate(bad))]


def rescale(rows, cols):
    # As the earlier weighted ranking score does: every term from 0 (best in the pool) to 1 (worst in the pool).
    table = [[0.0] * len(cols) for _ in rows]
    for k, c in enumerate(cols):
        values = [-BETTER[c] * r[c] for r in rows]
        lo, hi = min(values), max(values)
        for i, v in enumerate(values):
            table[i][k] = (v - lo) / (hi - lo)
    return table


def weight_sets(k):
    # Weights drawn evenly from all sets of k nonnegative weights that add up to 1.
    rng, out = random.Random(SEED), []
    for _ in range(DRAWS):
        e = [rng.expovariate(1) for _ in range(k)]
        total = sum(e)
        out.append([x / total for x in e])
    return out


def winners(rows, cols, sets):
    # The layout with the lowest weighted score for every weight set. Only layouts on the front can win.
    table, candidates = rescale(rows, cols), pareto(rows, cols)
    return [min(candidates, key=lambda i: (sum(a * b for a, b in zip(w, table[i])), i)) for w in sets]


def choose(rows, cols):
    won = winners(rows, cols, weight_sets(len(cols)))
    share = defaultdict(float)
    for i in won:
        share[i] += 1 / len(won)
    equal = winners(rows, cols, [[1 / len(cols)] * len(cols)])[0]
    alone = {c: min(range(len(rows)), key=lambda i: (-BETTER[c] * rows[i][c], rows[i]["linear_overlap_peak"])) for c in cols}
    return {"won": won, "share": dict(share), "equal": equal, "alone": alone, "front": pareto(rows, cols)}


def quantile(values, q):
    v = sorted(values)
    return v[min(len(v) - 1, int(q * len(v)))]


def variance_shares(rows, col):
    # Share of the variance between Noise levels, between Transform values within a Noise level, and between seeds.
    y = [r[col] for r in rows]
    m = statistics.fmean(y)
    total = sum((v - m) ** 2 for v in y)
    by_noise, by_cell = defaultdict(list), defaultdict(list)
    for r in rows:
        by_noise[r["noise"]].append(r[col])
        by_cell[(r["noise"], r["transform"])].append(r[col])
    noise = sum(len(v) * (statistics.fmean(v) - m) ** 2 for v in by_noise.values())
    cell = sum(len(v) * (statistics.fmean(v) - statistics.fmean(by_noise[k[0]])) ** 2 for k, v in by_cell.items())
    return noise / total, cell / total, max(0.0, 1 - (noise + cell) / total)


# ---------------------------------------------------------------- report pieces
def show(col, value):
    return "%.*f" % (DIGITS.get(col, 2), value)


def span(values, digits):
    lo, hi = min(values), max(values)
    return "%.*f" % (digits, lo) if round(lo, digits) == round(hi, digits) else "%.*f to %.*f" % (digits, lo, digits, hi)


def heat_table(cols, value, tip):
    s = ["<table class='heat'><tr><th></th>%s</tr>" % "".join("<th>%s</th>" % E(SHORT[c]) for c in cols)]
    for a in cols:
        s.append("<tr><td>%s</td>" % E(SHORT[a]))
        for b in cols:
            if a == b:
                s.append("<td class='self'></td>")
                continue
            v = value(a, b)
            s.append("<td title='%s' style='background: color-mix(in srgb, var(%s) %d%%, var(--div-mid))'>%+.2f</td>"
                     % (E(tip(a, b)), "--div-pos" if v >= 0 else "--div-neg", round(min(abs(v), 1) * 75), v))
        s.append("</tr>")
    s.append("</table>")
    return "".join(s)


def dot_histogram(rows, share, title):
    # One dot per layout, stacked in columns along the Linear overlap peak.
    W, L, R, T, B, r = 760, 16, 16, 28, 40, 3.5
    xs = [x["linear_overlap_peak"] for x in rows]
    ticks = A.nice_ticks(min(xs), max(xs), 8)
    x0, x1 = ticks[0], ticks[-1]
    step = 2 * r + 1
    bins = defaultdict(list)
    for i, x in enumerate(xs):
        bins[int((x - x0) / (x1 - x0) * (W - L - R) / step)].append(i)
    H = T + B + int(step * max(len(v) for v in bins.values())) + 6
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, E(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, E(title)))
    s.append('<line class="axis" x1="%g" x2="%g" y1="%g" y2="%g"/>' % (L, W - R, H - B, H - B))
    for t in ticks:
        s.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % (sx(t), H - B + 16, A.fmt(t)))
    s.append('<text x="%g" y="%g" text-anchor="middle">Linear overlap, peak (%%)</text>' % ((L + W - R) / 2, H - 6))
    for b, members in bins.items():
        members.sort(key=lambda i: (-share.get(i, 0), xs[i]))
        for level, i in enumerate(members):
            cx, cy = L + (b + 0.5) * step, H - B - r - 2 - level * step
            tip = "%s\nLinear overlap peak: %.2f%%\n%s" % (
                rows[i]["layout"], xs[i], "wins for %.1f%% of the weight sets" % (100 * share[i]) if i in share else "never wins")
            s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="6"/><circle class="%s" cx="%g" cy="%g" r="%g"/></g>'
                     % (E(tip), cx, cy, "s1" if i in share else "ctx", cx, cy, r))
    s.append("</svg>")
    return "".join(s)


def rules_plot(rules, title):
    # rules: (label, value, low, high, is context); one row each on a shared overlap axis
    W, L, R, T, rowh = 760, 250, 60, 30, 26
    H = T + rowh * len(rules) + 40
    ticks = A.nice_ticks(min(x[2] for x in rules), max(x[3] for x in rules), 8)
    x0, x1 = ticks[0], ticks[-1]
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    s = ['<svg width="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, W, H, E(title))]
    s.append('<text class="title" x="%d" y="14">%s</text>' % (L, E(title)))
    for t in ticks:
        s.append('<line class="grid" x1="%g" x2="%g" y1="%d" y2="%d"/>' % (sx(t), sx(t), T - 4, H - 36))
        s.append('<text x="%g" y="%d" text-anchor="middle">%s</text>' % (sx(t), H - 20, A.fmt(t)))
    s.append('<text x="%g" y="%d" text-anchor="middle">Linear overlap, peak (%%)</text>' % ((L + W - R) / 2, H - 4))
    for i, (label, value, lo, hi, context) in enumerate(rules):
        y = T + rowh * i + rowh / 2
        s.append('<text x="%d" y="%g" text-anchor="end">%s</text>' % (L - 10, y + 4, E(label)))
        if hi > lo:
            s.append('<line class="%s" x1="%g" x2="%g" y1="%g" y2="%g"/>' % ("ctxline" if context else "range", sx(lo), sx(hi), y, y))
        tip = "%s\n%.2f%%" % (label, value) + ("\nfrom %.2f%% to %.2f%%" % (lo, hi) if hi > lo else "")
        s.append('<g class="pt"><title>%s</title><circle class="hit" cx="%g" cy="%g" r="9"/><circle class="%s" cx="%g" cy="%g" r="4.5"/></g>'
                 % (E(tip), sx(value), y, "ctx" if context else "s1", sx(value), y))
        s.append('<text x="%g" y="%g">%.2f</text>' % (sx(max(value, hi)) + 9, y + 4, value))
    s.append("</svg>")
    return "".join(s)


def small_set(rows, title, note, console):
    # A few layouts on different grids: the score's metrics, the front and the share of weight sets won.
    cols = varying(rows, SCORE_COLS)
    c = choose(rows, cols)
    keys = cols + ["linear_overlap_peak", "forsch_overlap_peak"]
    best = {k: (max if BETTER.get(k, -1) > 0 else min)(r[k] for r in rows) for k in keys}
    s = ["<h3>%s</h3><p>%s</p><table><tr><th>Layout</th>%s<th>Linear overlap peak (%%)</th><th>Forsch overlap peak (%%)</th>"
         "<th>Candidate</th><th class='left'>Wins, share of weight sets</th></tr>"
         % (E(title), note, "".join("<th>%s</th>" % E(SHORT[col]) for col in cols))]
    console.append("   " + title)
    for i, r in sorted(enumerate(rows), key=lambda x: x[1]["linear_overlap_peak"]):
        cells = ["<td%s>%s</td>" % (" class='best'" if r[k] == best[k] else "", show(k, r[k])) for k in keys]
        share = c["share"].get(i, 0)
        s.append("<tr><td>%s%s</td>%s<td>%s</td><td class='bar'><span style='width: %.0fpx'></span>%.1f%%</td></tr>"
                 % (E(r["layout"]), " *" if i == c["equal"] else "", "".join(cells), "yes" if i in c["front"] else "no", 150 * share, 100 * share))
        console.append("      %-30s %s | lin %.2f forsch %.2f | candidate %-3s wins %5.1f%%%s" % (
            r["layout"], " ".join("%s %s" % (SHORT[col], show(col, r[col])) for col in cols), r["linear_overlap_peak"],
            r["forsch_overlap_peak"], "yes" if i in c["front"] else "no", 100 * share, "  <- equal weights" if i == c["equal"] else ""))
    s.append("</table><p class='muted'>Sorted by Linear overlap peak. * picked with equal weights.</p>")
    lowest = min(range(len(rows)), key=lambda i: rows[i]["linear_overlap_peak"])
    mean_pick = sum(share * rows[i]["linear_overlap_peak"] for i, share in c["share"].items())
    direction = A.spearman([r["dir_mean"] for r in rows], [r["linear_overlap_peak"] for r in rows])
    s.append("<p>The layout with the lowest overlap (%s, %.2f%%) wins for %.1f%% of the weight sets. Averaged over the weight sets, the "
             "layout picked has a Linear overlap peak of %.2f%%. Spearman correlation of direction error with the Linear overlap peak "
             "over these layouts: %+.2f.</p>" % (E(rows[lowest]["layout"]), rows[lowest]["linear_overlap_peak"], 100 * c["share"].get(lowest, 0), mean_pick, direction))
    console.append("      lowest overlap %s wins %.1f%%; mean overlap of the pick %.2f; Spearman direction-overlap %+.2f" % (
        rows[lowest]["layout"], 100 * c["share"].get(lowest, 0), mean_pick, direction))
    return "".join(s), c, mean_pick


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    console = []
    grid_metrics = fixed_grid_metrics()
    rows = load_fixed(grid_metrics)
    nyu = dict(grid_metrics["NYU"], layout="NYU")
    n = len(rows)
    overlap = [r["linear_overlap_peak"] for r in rows]
    rank = A.ranks(overlap)
    lowest, highest, median = min(overlap), max(overlap), statistics.median(overlap)
    levels = sorted({r["noise"] for r in rows})
    big_levels = [v for v in levels if sum(1 for r in rows if r["noise"] == v) >= 10]

    # ---- 1. Do the metrics agree?
    cols = varying(rows, HEADLINE_COLS)
    mirrored = "false_pairs" in cols and len({r["pairs_kept"] + r["false_pairs"] for r in rows}) == 1
    if mirrored:
        cols.remove("false_pairs")
    bad = {c: [-BETTER[c] * r[c] for r in rows] for c in cols}
    overall, within = {}, {}
    for a in cols:
        for b in cols:
            if a == b:
                continue
            overall[(a, b)] = A.spearman(bad[a], bad[b])
            per_level = []
            for v in big_levels:
                idx = [i for i, r in enumerate(rows) if r["noise"] == v]
                rho = A.spearman([bad[a][i] for i in idx], [bad[b][i] for i in idx])
                if rho is not None:
                    per_level.append(rho)
            within[(a, b)] = per_level
    pairs = [(a, b) for i, a in enumerate(cols) for b in cols[i + 1:]]
    mean_within = {p: statistics.fmean(within[p]) for p in pairs}
    with open(os.path.join(OUT, "metric_agreement.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["metric_a", "metric_b", "spearman_all_layouts", "within_noise_mean", "within_noise_min", "within_noise_max"])
        for p in pairs:
            w.writerow([p[0], p[1], "%.3f" % overall[p], "%.3f" % mean_within[p], "%.3f" % min(within[p]), "%.3f" % max(within[p])])
    agree_all = sum(1 for p in pairs if overall[p] > 0)
    w_agree = sum(1 for p in pairs if mean_within[p] >= 0.2)
    w_conflict = sorted((p for p in pairs if mean_within[p] <= -0.2), key=lambda p: mean_within[p])
    console.append("1. Agreement over %d layouts, %d metrics, %d pairs" % (n, len(cols), len(pairs)))
    console.append("   all layouts: %d pairs positive, lowest %+.2f, median %+.2f" % (
        agree_all, min(overall[p] for p in pairs), statistics.median(overall[p] for p in pairs)))
    console.append("   within a Noise level: %d pairs at +0.2 or more, %d between, %d at -0.2 or less" % (
        w_agree, len(pairs) - w_agree - len(w_conflict), len(w_conflict)))
    for p in w_conflict:
        console.append("      %-13s against %-13s %+.2f (levels %s)" % (SHORT[p[0]], SHORT[p[1]], mean_within[p], " ".join("%+.2f" % v for v in within[p])))

    # ---- 2. Which setting moves which metric
    score_cols = varying(rows, SCORE_COLS)
    shares = {c: variance_shares(rows, c) for c in score_cols + ["linear_overlap_peak"]}
    low_noise = [r for r in rows if r["noise"] <= 0.05]
    transforms = sorted({r["transform"] for r in low_noise})
    by_transform = {t: [r for r in low_noise if r["transform"] == t] for t in transforms}
    console.append("2. Share of variance: Noise / Transform within Noise / seed")
    for col, v in shares.items():
        console.append("   %-20s %5.1f%% %5.1f%% %5.1f%%" % (col, 100 * v[0], 100 * v[1], 100 * v[2]))
    console.append("   means by Transform over the %d layouts at Noise 0 and 0.05:" % len(low_noise))
    for t in transforms:
        console.append("      t %-4g %s | lin %.2f" % (
            t, " ".join("%s %.2f" % (SHORT[x], statistics.fmean(r[x] for r in by_transform[t])) for x in score_cols),
            statistics.fmean(r["linear_overlap_peak"] for r in by_transform[t])))

    # ---- 3. Candidates and weights
    c = choose(rows, score_cols)
    front, share = c["front"], c["share"]
    front_all = pareto(rows, cols)
    picked = [overlap[i] for i in c["won"]]
    picked_rank = [rank[i] for i in c["won"]]
    ordered = sorted(share.items(), key=lambda kv: -kv[1])
    ten_lowest = set(sorted(range(n), key=lambda i: overlap[i])[:10])
    in_top10 = sum(1 for i in c["won"] if i in ten_lowest) / DRAWS
    winner_noise = max(rows[i]["noise"] for i in share)
    if winner_noise > 0.2:
        raise SystemExit("A Noise %g layout wins: the pool table and its text assume none above 0.2 does." % winner_noise)
    console.append("3. Candidates on %s: %d of %d layouts; on all %d metrics: %d" % (
        ", ".join(SHORT[x] for x in score_cols), len(front), n, len(cols), len(front_all)))
    for col in score_cols + ["linear_overlap_peak"]:
        console.append("   %-20s all %s | candidates %s | winners %s" % (
            col, span([r[col] for r in rows], 2), span([rows[i][col] for i in front], 2), span([rows[i][col] for i in share], 2)))
    console.append("   %d weight sets: %d different winners; top: %s" % (
        DRAWS, len(share), ", ".join("%s %.1f%%" % (rows[i]["layout"], 100 * s) for i, s in ordered[:5])))
    console.append("   overlap of the pick: median %.2f, 95th percentile %.2f, worst %.2f | set lowest %.2f median %.2f highest %.2f" % (
        statistics.median(picked), quantile(picked, 0.95), max(picked), lowest, median, highest))
    console.append("   rank of the pick: median %.0f, worst %.0f of %d; among the 10 lowest-overlap layouts for %.1f%% of the weight sets" % (
        statistics.median(picked_rank), max(picked_rank), n, 100 * in_top10))
    console.append("   highest Noise of a winner: %g" % winner_noise)
    console.append("   equal weights: %s, overlap %.2f (rank %.0f)" % (rows[c["equal"]]["layout"], overlap[c["equal"]], rank[c["equal"]]))
    for col, i in c["alone"].items():
        console.append("   %-13s alone: %s, overlap %.2f (rank %.0f)" % (SHORT[col], rows[i]["layout"], overlap[i], rank[i]))
    own_cols = [x for x, _ in OWN]
    own = choose(rows, own_cols)
    own_picked = [overlap[i] for i in own["won"]]
    console.append("   generator's own terms (%s): %d winners, overlap of the pick median %.2f worst %.2f; equal weights %s %.2f" % (
        ", ".join(own_cols), len(own["share"]), statistics.median(own_picked), max(own_picked), rows[own["equal"]]["layout"], overlap[own["equal"]]))

    with open(os.path.join(OUT, "fixed_grid_layouts.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["layout", "noise", "transform", "seed"] + score_cols + [
            "linear_overlap_peak", "linear_overlap_rank", "forsch_overlap_peak", "candidate_on_score_metrics", "candidate_on_all_metrics",
            "share_of_weight_sets_won", "equal_weights_pick"])
        for i, r in enumerate(rows):
            w.writerow([r["layout"], "%g" % r["noise"], "%g" % r["transform"], "%g" % r["seed"]] + ["%g" % r[x] for x in score_cols] + [
                "%g" % overlap[i], "%g" % rank[i], "%g" % r["forsch_overlap_peak"], int(i in front), int(i in front_all),
                "%.4f" % share.get(i, 0), int(i == c["equal"])])

    # ---- 4. The rescaling depends on the pool
    pools = [("Noise 0 and 0.05", [r for r in rows if r["noise"] <= 0.05]), ("Noise up to 0.1", [r for r in rows if r["noise"] <= 0.1]),
             ("Noise up to 0.2", [r for r in rows if r["noise"] <= 0.2]), ("All %d layouts" % n, rows), ("All %d and the NYU map" % n, rows + [nyu])]
    sets = weight_sets(len(score_cols))
    reference = [rows[i]["layout"] for i in c["won"]]
    pool_rows = []
    console.append("4. Pools")
    for name, pool in pools:
        won = [pool[i]["layout"] for i in winners(pool, score_cols, sets)]
        equal = pool[winners(pool, score_cols, [[1 / len(score_cols)] * len(score_cols)])[0]]
        same = sum(1 for a, b in zip(won, reference) if a == b) / DRAWS
        nyu_share = sum(1 for a in won if a == "NYU") / DRAWS
        pool_rows.append((name, len(pool), equal["layout"], equal["linear_overlap_peak"], len(set(won)), same, nyu_share))
        console.append("   %-24s n %3d | equal weights: %-20s %.2f | %2d winners | same winner as in all %d: %5.1f%% | NYU wins %.1f%%" % (
            name, len(pool), equal["layout"], equal["linear_overlap_peak"], len(set(won)), n, 100 * same, 100 * nyu_share))
    with open(os.path.join(OUT, "pools.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "layouts", "equal_weights_pick", "pick_linear_overlap_peak", "different_winners", "share_same_winner_as_all", "share_nyu_wins"])
        for p in pool_rows:
            w.writerow([p[0], p[1], p[2], "%g" % p[3], p[4], "%.4f" % p[5], "%.4f" % p[6]])

    # ---- 5. Which morph scores tell layouts apart
    morph_rows = []

    def morph_row(name, grid, values):   # values: (Linear overlap peak, Linear crossing peak, Forsch crossing peak, area change mean)
        morph_rows.append((name, grid, len(values), span([v[0] for v in values], 1), span([v[1] for v in values], 0),
                           span([v[2] for v in values], 0), span([v[3] for v in values], 3)))

    stored = lambda m: (m["linear_overlap_peak"], m["linear_crossing_peak"], m["forsch_crossing_peak"], m["linear_area_change_mean"])
    cm = county_morph()
    page = lambda k: (cm[k]["linear"][0], cm[k]["linear"][1], cm[k]["forsch"][1], cm[k]["linear"][2])
    county_key = lambda r: r["layout"] if r["layout"] in cm else r["layout"] + "-start"

    def grids(group):   # grids are told apart by the number of hex pairs and the area change, which follows the cell size
        return len({(r["hex_pairs"], round(r["linear_area_change_mean"] if "linear_area_change_mean" in r else page(county_key(r))[3], 4)) for r in group})

    morph_row("District candidates, swap layouts and the NYU map", "the NYU grid", [stored(m) for m in grid_metrics.values()])
    swap_count = len(grid_metrics) - n - 1
    for s in sorted(k[:-len("-start")] for k in cm if k.endswith("-start")):
        members = [k for k in cm if k.startswith(s + "-")]
        swap_count += len(members) - 1
        morph_row("County swap layouts from %s" % s, "one grid", [page(k) for k in members])
    evidence = [numbers(r) for r in read(os.path.join(ROOT, "evidence", "layout_metrics.csv"))]
    county = load_county()
    morph_row("The %d district layouts of evidence/" % len(evidence), "%d grids" % grids(evidence), [stored(r) for r in evidence])
    morph_row("The %d county layouts" % len(county), "%d grids" % grids(county),
              [page(county_key(r)) for r in county])
    console.append("5. Morph scores by group: count | Linear overlap peak | self-crossing peak Linear | Forsch | area change mean")
    for m in morph_rows:
        console.append("   %-50s %-12s %4d | %-12s | %-8s | %-6s | %s" % m)
    with open(os.path.join(OUT, "morph_scores_by_grid.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["layouts", "grid", "count", "linear_overlap_peak", "linear_self_crossing_peak", "forsch_self_crossing_peak", "area_change_mean"])
        w.writerows(morph_rows)

    # ---- 6. Layouts on different grids
    console.append("6. Layouts on different grids")
    district_html, district_choice, district_pick = small_set(
        evidence, "The %d district layouts of evidence/" % len(evidence),
        "%d grids: the NYU map and the two fixed-grid layouts share one." % grids(evidence), console)
    others = [r for r in evidence if r["layout"] != "NYU"]
    rho_others = A.spearman([r["dir_mean"] for r in others], [r["linear_overlap_peak"] for r in others])
    district_html += ("<p>Without the NYU map, the Spearman correlation of direction error with the Linear overlap peak over the other %d "
                      "layouts is %+.2f: across grids, direction error does not order these layouts.</p>" % (len(others), rho_others))
    console.append("      without NYU: Spearman direction-overlap %+.2f over %d layouts" % (rho_others, len(others)))
    county_html, _, _ = small_set(
        county, "The %d county layouts" % len(county),
        "Mainland counties, %d grids: nine layouts from the generator (the three at Transform 0 share a grid) and the two Meulemans layouts." % grids(county), console)

    # ---------------------------------------------------------------- page
    winner_ids = list(share)
    pairs_text = "all %d" % len(pairs) if agree_all == len(pairs) else "%d of the %d" % (agree_all, len(pairs))
    P = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
         "<title>Choosing a layout</title><style>%s</style></head><body><div class='viz-root'>" % STYLE]
    P.append("<h1>Can the layout metrics pick one best layout?</h1><p>An analysis of scores that are already stored. No layout was "
             "generated or scored for it, and nothing here tests a prediction.</p>")
    P.append("<h2>Summary</h2><ul>")
    P.append("<li><b>Keeping away from the poor layouts does not depend on the weights.</b> Over the %d district layouts on the NYU grid, "
             "%s pairs of metrics get better together. For %s random sets of weights on the score's metrics, the layout "
             "with the best score always came from Noise %g or lower and had a Linear overlap peak of at most %.2f%%, within %.1f points "
             "of the lowest in the set (%.2f%%). The set runs up to %.2f%%.</li>"
             % (n, pairs_text, format(DRAWS, ","), winner_noise, max(picked), max(picked) - lowest, lowest, highest))
    P.append("<li><b>Among the good layouts the weights decide, and the differences are small.</b> %d layouts are not beaten on every "
             "score metric by another one, %d different layouts win for some weights, and the most frequent winner wins for %.0f%% of "
             "the weight sets. The winners differ by %.1f degrees of direction error and %.1f points of Linear overlap peak.</li>"
             % (len(front), len(share), 100 * ordered[0][1], max(rows[i]["dir_mean"] for i in winner_ids) - min(rows[i]["dir_mean"] for i in winner_ids),
                max(overlap[i] for i in winner_ids) - min(overlap[i] for i in winner_ids)))
    P.append("<li><b>Within one Noise level some metrics trade against each other.</b> The strongest: %s.</li>" % "; ".join(
        "%s against %s (%+.2f)" % (E(SHORT[a]), E(SHORT[b]), mean_within[(a, b)]) for a, b in w_conflict[:3]))
    P.append("<li><b>Of the three morph scores, only the overlap tells layouts on one grid apart.</b> Self-crossings and area change are the "
             "same for every layout on a grid, also after hundreds of swaps.</li>")
    P.append("<li><b>The 0 to 1 rescaling makes the winner depend on which layouts are in the pool.</b> Adding the NYU map to the pool "
             "changes the winner for %.0f%% of the weight sets, although the NYU map itself wins for only %.1f%%. Leaving out the Noise 0.4 "
             "layouts, none of which ever wins, changes it for %.0f%%.</li>" % (100 * (1 - pool_rows[4][5]), 100 * pool_rows[4][6], 100 * (1 - pool_rows[2][5])))
    P.append("<li><b>Across grids the score's metrics and the overlap part ways.</b> Among the %d district layouts of <code>evidence/</code>, "
             "the layout with the lowest overlap wins for %.1f%% of the weight sets, and the layout picked has a Linear overlap peak of "
             "%.2f%% on average against a lowest of %.2f%%. Only %d layouts, so this is a pointer and not a result.</li></ul>"
             % (len(evidence), 100 * district_choice["share"].get(min(range(len(evidence)), key=lambda i: evidence[i]["linear_overlap_peak"]), 0),
                district_pick, min(r["linear_overlap_peak"] for r in evidence), len(evidence)))

    P.append("<h2>The layouts</h2><table><tr><th>Set</th><th>Layouts</th><th>Grids</th><th class='left'>Used for</th></tr>"
             "<tr><td>District candidates of <code>fixed-grid-overlap/</code></td><td>%d</td><td>1</td><td class='left'>Agreement, settings, candidates, weights, pools</td></tr>"
             "<tr><td>District layouts of <code>evidence/</code></td><td>%d</td><td>%d</td><td class='left'>Layouts on different grids</td></tr>"
             "<tr><td>County layouts of <code>county-direction/</code></td><td>%d</td><td>%d</td><td class='left'>Layouts on different grids</td></tr>"
             "<tr><td>Swap layouts of <code>swap-test/</code> and <code>county-direction/</code></td><td>%d</td><td>4</td><td class='left'>Morph scores on one grid</td></tr></table>"
             % (n, len(evidence), grids(evidence), len(county), grids(county), swap_count))
    P.append("<p>The score's metrics are the five terms of the weighted ranking score, as <code>evidence/evaluate_layouts.py</code> measures "
             "them: %s. On one grid Roughness is the same for every layout and drops out, as it does in the score.</p>" % ", ".join(E(LABEL[x]) for x in SCORE_COLS))

    P.append("<h2>Do the metrics agree?</h2><p>Spearman correlation between every two layout metrics over the %d district layouts. Every "
             "metric is first turned so that higher means worse. A positive number means the two get better together; a negative number "
             "means one gets better as the other gets worse.%s</p>" % (
                 n, " False neighbour pairs is left out: on one grid it is the number of hex pairs minus the pairs kept." if mirrored else ""))
    P.append("<p class='muted'><span class='swatch' style='background: var(--div-pos)'></span>better together"
             "<span class='swatch' style='background: var(--div-neg)'></span>one at the other's cost"
             "<span class='swatch' style='background: var(--div-mid)'></span>unrelated</p>")
    P.append("<h3>All %d layouts</h3>" % n + heat_table(cols, lambda a, b: overall[(a, b)], lambda a, b: "%s and %s" % (LABEL[a], LABEL[b])))
    P.append("<p>%s pairs are positive (the lowest is %+.2f): a layout that is poor on one metric is poor on the others. Noise is "
             "behind most of this, because it makes every metric worse at once.</p>" % (pairs_text.capitalize(), min(overall[p] for p in pairs)))
    P.append("<h3>Within one Noise level</h3><p>The same, computed inside each of the Noise levels %s (%d layouts each) and averaged. "
             "Hover over a cell for the range over the levels.</p>" % (
                 ", ".join("%g" % v for v in big_levels), sum(1 for r in rows if r["noise"] == big_levels[0])))
    P.append(heat_table(cols, lambda a, b: statistics.fmean(within[(a, b)]),
                        lambda a, b: "%s and %s: %+.2f to %+.2f over the levels" % (LABEL[a], LABEL[b], min(within[(a, b)]), max(within[(a, b)]))))
    P.append("<p>Once Noise is fixed, %d of the %d pairs still agree (+0.2 or more), %d are unrelated and %d trade against each other "
             "(-0.2 or less): %s.</p>" % (w_agree, len(pairs), len(pairs) - w_agree - len(w_conflict), len(w_conflict),
                                          ", ".join("%s against %s" % (E(SHORT[a]), E(SHORT[b])) for a, b in w_conflict)))

    P.append("<h2>Which setting moves which metric</h2><p>Share of each metric's variance over the %d layouts that lies between Noise levels, "
             "between Transform values inside a Noise level, and between seeds.</p><table><tr><th>Metric</th><th>Noise</th>"
             "<th>Transform</th><th>Seed</th></tr>" % n)
    for col, v in shares.items():
        P.append("<tr><td>%s</td><td>%.0f%%</td><td>%.0f%%</td><td>%.0f%%</td></tr>" % (
            E(LABEL.get(col, "Linear overlap, peak (%)")), 100 * v[0], 100 * v[1], 100 * v[2]))
    P.append("</table><p>Means by Transform over the %d layouts at Noise 0 and 0.05 (%d per row):</p><table><tr><th>Transform</th>%s"
             "<th>Linear overlap peak (%%)</th></tr>" % (len(low_noise), len(by_transform[transforms[0]]), "".join("<th>%s</th>" % E(LABEL[x]) for x in score_cols)))
    for t in transforms:
        P.append("<tr><td>%g</td>%s<td>%.2f</td></tr>" % (
            t, "".join("<td>%.*f</td>" % (min(DIGITS[x] + 1, 2), statistics.fmean(r[x] for r in by_transform[t])) for x in score_cols),
            statistics.fmean(r["linear_overlap_peak"] for r in by_transform[t])))
    P.append("</table>")

    P.append("<h2>How many candidates are left</h2><p>A layout stays a candidate if no other layout is at least as good on every metric and "
             "better on one. On the %d score metrics that vary here, %d of the %d layouts stay; on all %d metrics above, %d stay.</p>"
             "<table><tr><th>Metric</th><th>All %d layouts</th><th>The %d candidates</th><th>The %d that win for some weights</th></tr>"
             % (len(score_cols), len(front), n, len(cols), len(front_all), n, len(front), len(share)))
    for col in score_cols:
        P.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            E(LABEL[col]), span([r[col] for r in rows], DIGITS[col]), span([rows[i][col] for i in front], DIGITS[col]),
            span([rows[i][col] for i in winner_ids], DIGITS[col])))
    P.append("<tr><td>Linear overlap, peak (%%)</td><td>%s</td><td>%s</td><td>%s</td></tr></table>" % (
        span(overlap, 2), span([overlap[i] for i in front], 2), span([overlap[i] for i in winner_ids], 2)))

    P.append("<h2>Does the choice depend on the weights?</h2><p>%s sets of weights for the %d score metrics, drawn evenly from all sets of "
             "nonnegative weights that add up to 1. As in the earlier weighted ranking score "
             "(<code>experiments/weighted-ranking-original/</code>), every metric is rescaled from 0 (best in the pool) "
             "to 1 (worst), and the layout with the lowest weighted mean wins.</p>" % (format(DRAWS, ","), len(score_cols)))
    P.append("<div class='legend'><span style='--c: var(--series-1)'>Wins for at least one weight set (%d layouts)</span>"
             "<span class='ctx'>Never wins (%d layouts)</span></div>" % (len(share), n - len(share)))
    P.append(dot_histogram(rows, share, "The %d layouts by Linear overlap peak" % n))
    P.append("<p>The winners are all at the low end: the layout picked has a Linear overlap peak between %.2f%% and %.2f%% (median %.2f%%), "
             "and its overlap rank runs from %.0f to %.0f of %d (for %.0f%% of the weight sets it is one of the ten lowest). But no single layout "
             "wins:</p>" % (min(picked), max(picked), statistics.median(picked), min(picked_rank), max(picked_rank), n, 100 * in_top10))
    P.append("<table><tr><th>Layout</th><th class='left'>Wins, share of weight sets</th>%s<th>Linear overlap peak (%%)</th><th>Overlap rank of %d</th></tr>"
             % ("".join("<th>%s</th>" % E(SHORT[x]) for x in score_cols), n))
    for i, s in ordered:
        P.append("<tr><td>%s</td><td class='bar'><span style='width: %.0fpx'></span>%.1f%%</td>%s<td>%.2f</td><td>%.0f</td></tr>"
                 % (E(rows[i]["layout"]), 300 * s, 100 * s, "".join("<td>%s</td>" % show(x, rows[i][x]) for x in score_cols), overlap[i], rank[i]))
    P.append("</table>")
    rules = [("Lowest overlap in the set", lowest, lowest, lowest, True)]
    rules += [("%s alone" % SHORT[col], overlap[i], overlap[i], overlap[i], False) for col, i in c["alone"].items()]
    rules += [("Equal weights", overlap[c["equal"]], overlap[c["equal"]], overlap[c["equal"]], False),
              ("Random weights: median and range", statistics.median(picked), min(picked), max(picked), False),
              ("Median layout of the set", median, median, median, True), ("Highest overlap in the set", highest, highest, highest, True)]
    P.append(rules_plot(rules, "Linear overlap peak of the layout each rule picks"))
    P.append("<p>With the generator's own terms in place of the measured ones (%s) the picture is the same: %d different winners, and the "
             "layout picked has a Linear overlap peak of at most %.2f%% (median %.2f%%).</p>"
             % (", ".join(label for _, label in OWN), len(own["share"]), max(own_picked), statistics.median(own_picked)))

    P.append("<h2>The rescaling depends on the pool</h2><p>The same weight sets, with the 0 to 1 rescaling done over different pools of layouts. "
             "Layouts that never win still set the range of every metric, so adding or removing them changes how much each metric counts.</p>"
             "<table><tr><th>Pool</th><th>Layouts</th><th>Equal weights pick</th><th>Its Linear overlap peak (%%)</th><th>Different winners</th>"
             "<th>Same winner as in all %d</th><th>NYU map wins</th></tr>" % n)
    for name, count, layout, value, different, same, nyu_share in pool_rows:
        P.append("<tr><td>%s</td><td>%d</td><td>%s</td><td>%.2f</td><td>%d</td><td>%.0f%%</td><td>%s</td></tr>"
                 % (E(name), count, E(layout), value, different, 100 * same, "%.1f%%" % (100 * nyu_share) if name.endswith("NYU map") else ""))
    P.append("</table>")

    P.append("<h2>Which morph scores tell layouts apart</h2><p>The morph pages report three scores per frame: overlap, the number of regions "
             "whose outline crosses itself, and the area-change rate. The range of each over groups of layouts:</p><table><tr><th>Layouts</th>"
             "<th>Grid</th><th>Count</th><th>Linear overlap peak (%)</th><th>Self-crossing peak, Linear</th><th>Self-crossing peak, Forsch</th>"
             "<th>Area change, mean</th></tr>")
    for m in morph_rows:
        P.append("<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % ((E(m[0]), E(m[1])) + m[2:]))
    P.append("</table><p>On one grid, self-crossings and area change are the same whichever region goes to which cell, also after hundreds of "
             "swaps. They belong to the morph method and to the grid. Only the overlap changes with the assignment.</p>")

    P.append("<h2>Layouts on different grids</h2><p>The two sets with layouts on different grids are small, so this is a description only. Here "
             "Roughness varies and is one of the five score metrics. The best value of every column is in bold.</p>")
    P.append(district_html + county_html)

    P.append("<h2>Limits</h2><ul><li>All %d candidates share one grid and one generator. The two sets with different grids have %d and %d layouts.</li>"
             "<li>The morph overlap is the only outcome. Nothing here says which layout reads best as a map.</li>"
             "<li>The weight sets are drawn evenly; a user's weights need not be.</li>"
             "<li>The candidates differ by small amounts; whether such differences can be seen in the morph was not checked.</li>"
             "<li>Exploratory: no prediction was written beforehand, and a first look at four metrics came before this analysis.</li></ul>"
             % (n, len(evidence), len(county)))
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "layout_choice.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))
    print("\n".join(console))


if __name__ == "__main__":
    main()
