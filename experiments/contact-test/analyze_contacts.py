#!/usr/bin/env python3
# Contact test analysis: is losing neighbour contact a cause of morph overlap of its own, apart from
# direction error? README.md gives the design and the predictions, written before the scores were seen.
#
#   python experiments/contact-test/analyze_contacts.py
#
# Needs contacts_manifest.csv (make_contact_swaps.cjs), contacts_morph.csv (evidence/morph_scores.cjs),
# contacts-metrics/layout_metrics.csv (evidence/evaluate_layouts.py) and the results of ../swap-test/
# (results/swap_results.csv and held_results.csv), which give the rates the predictions use.
#
# Fixed in advance (README.md, Predictions): the five predictions, checked here one by one.
# Writes results/contact_results.csv, results/arm_summary.csv and results/contact_test.html.
import csv, html, importlib.util, os, statistics, sys
from collections import defaultdict

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SWAP_TEST = os.path.join(os.path.dirname(HERE), "swap-test")
spec = importlib.util.spec_from_file_location("analyze_swaps", os.path.join(SWAP_TEST, "analyze_swaps.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
A, MEASURES, ols = S.A, S.MEASURES, S.ols
OUT = os.path.join(HERE, "results")
E = html.escape

ARMS = ["fewer-contacts", "more-contacts", "raise-direction", "lower-direction"]
ARM_LABEL = {"fewer-contacts": "Fewer contacts", "more-contacts": "More contacts",
             "raise-direction": "Raise direction", "lower-direction": "Lower direction"}
# Hue says which measure the arm changes; a filled mark and a solid line make the layout worse on it,
# a hollow mark and a dashed line make it better.
ARM_MARK = {"fewer-contacts": ("s2", "l2"), "more-contacts": ("s2h", "l2 dash"),
            "raise-direction": ("s1", "l1"), "lower-direction": ("s1h", "l1 dash")}
ARM_COLOR = {"fewer-contacts": "--series-2", "more-contacts": "--series-2", "raise-direction": "--series-1", "lower-direction": "--series-1"}
S.ARMS, S.ARM_LABEL, S.ARM_MARK = ARMS, ARM_LABEL, ARM_MARK      # the plotting helpers of the swap test read these
STYLE = S.EXTRA_STYLE + """
svg .s2h { fill: var(--surface-1); stroke: var(--series-2); stroke-width: 2; }
td.yes { color: var(--series-3); font-weight: 600; } td.no { color: var(--series-2); font-weight: 600; }
td.left, th.left { text-align: left; }
"""


def legend():
    return '<div class="legend">%s</div>' % "".join(
        '<span%s style="--c: var(%s)">%s</span>' % (' class="hollow"' if ARM_MARK[a][0].endswith("h") else "", ARM_COLOR[a], ARM_LABEL[a])
        for a in ARMS)


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def r_squared(columns, y, coef):
    fitted = [coef[0] + sum(b * c[i] for b, c in zip(coef[1:], columns)) for i in range(len(y))]
    my = statistics.fmean(y)
    return 1 - sum((a - f) ** 2 for a, f in zip(y, fitted)) / sum((a - my) ** 2 for a in y)


def main():
    os.makedirs(OUT, exist_ok=True)
    morph = S.load_morph(os.path.join(HERE, "contacts_morph.csv"))
    metrics = {r["layout"]: r for r in read(os.path.join(HERE, "contacts-metrics", "layout_metrics.csv"))}

    # The rates of the earlier tests: change of each overlap measure per degree and per pair that lost contact.
    earlier = [r for f in ("swap_results.csv", "held_results.csv") for r in read(os.path.join(SWAP_TEST, "results", f)) if r["arm"] != "start"]
    e_dir = [float(r["d_direction"]) for r in earlier]
    e_lost = [-float(r["d_pairs_kept"]) for r in earlier]
    rate = {}
    for k, _ in MEASURES:
        y = [float(r["d_" + k]) for r in earlier]
        joint = ols([e_dir, e_lost], y)
        rate[k] = {"direction": ols([e_dir], y)[1], "contact": ols([e_lost], y)[1], "joint": (joint[1], joint[2])}

    rows, first = [], {}
    worst_dir = count_mismatch = 0
    for m in read(os.path.join(HERE, "contacts_manifest.csv")):
        e = metrics[m["id"]]
        worst_dir = max(worst_dir, abs(float(m["direction_error"]) - float(e["dir_mean"])))
        count_mismatch += int(m["pairs_in_contact"]) != int(float(e["pairs_kept"]))
        row = {"id": m["id"], "start": m["start"], "label": m["start_label"], "arm": m["arm"], "seed": int(m["seed"]), "swaps": int(m["swaps"]),
               "direction": float(e["dir_mean"]), "contacts": int(float(e["pairs_kept"])), "reversed": int(float(e["dir_over_90"])),
               "movement": float(m["movement"])}
        for k, _ in MEASURES:
            row[k] = morph[m["id"]][k]
        if m["arm"] == "start":
            first[m["start"]] = row
        rows.append(row)
    for row in rows:
        f = first[row["start"]]
        row["d_direction"] = row["direction"] - f["direction"]
        row["lost"] = f["contacts"] - row["contacts"]           # pairs that lost contact; negative when contacts were added
        for k, _ in MEASURES:
            row["d_" + k] = row[k] - f[k]
            row["joint_" + k] = rate[k]["joint"][0] * row["d_direction"] + rate[k]["joint"][1] * row["lost"]
    swap_rows = [r for r in rows if r["arm"] != "start"]
    starts = list(first)
    # The checkpoints every full run reaches; runs that stop early add other swap counts.
    runs_total = len({(r["start"], r["arm"], r["seed"]) for r in swap_rows})
    steps = sorted(n for n in {r["swaps"] for r in swap_rows} if sum(1 for r in swap_rows if r["swaps"] == n) > runs_total / 3)

    with open(os.path.join(OUT, "contact_results.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        keys = [k for k, _ in MEASURES]
        w.writerow(["id", "start", "label", "arm", "seed", "swaps", "direction", "pairs_in_contact", "reversed", "movement"] + keys +
                   ["d_direction", "pairs_lost"] + ["d_" + k for k in keys] + ["joint_fit_" + k for k in keys])
        for r in rows:
            w.writerow([r["id"], r["start"], r["label"], r["arm"], r["seed"], r["swaps"], "%.4f" % r["direction"], r["contacts"], r["reversed"], "%.5f" % r["movement"]] +
                       ["%.4f" % r[k] for k in keys] + ["%.4f" % r["d_direction"], r["lost"]] + ["%.4f" % r["d_" + k] for k in keys] + ["%.4f" % r["joint_" + k] for k in keys])

    # The last layout of every run, and their mean per start and arm.
    last = {}
    for r in swap_rows:
        key = (r["start"], r["arm"], r["seed"])
        if key not in last or r["swaps"] > last[key]["swaps"]:
            last[key] = r
    cells = defaultdict(list)
    for (s, arm, _), r in last.items():
        cells[(s, arm)].append(r)
    mean = lambda rs, k: statistics.fmean(r[k] for r in rs)
    with open(os.path.join(OUT, "arm_summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["start", "label", "arm", "swaps", "d_direction", "pairs_lost"] + ["d_" + k for k, _ in MEASURES] + ["joint_fit_" + k for k, _ in MEASURES])
        for s in starts:
            for arm in ARMS:
                rs = cells[(s, arm)]
                w.writerow([s, first[s]["label"], arm, "/".join(str(r["swaps"]) for r in rs), "%.3f" % mean(rs, "d_direction"), "%.1f" % mean(rs, "lost")] +
                           ["%.3f" % mean(rs, "d_" + k) for k, _ in MEASURES] + ["%.3f" % mean(rs, "joint_" + k) for k, _ in MEASURES])

    # Slopes inside this test: per pair lost over the contact arms, per degree over the direction arms, and both over everything.
    def fit(group, x, k):
        b = ols([[r[x] for r in group]], [r["d_" + k] for r in group])
        return b, A.pearson([r[x] for r in group], [r["d_" + k] for r in group])
    arm_rows = {a: [r for r in swap_rows if r["arm"] == a] for a in ARMS}
    contact_rows = arm_rows["fewer-contacts"] + arm_rows["more-contacts"]
    direction_rows = arm_rows["raise-direction"] + arm_rows["lower-direction"]
    slopes = {}
    for k, _ in MEASURES:
        y = [r["d_" + k] for r in swap_rows]
        cols = [[r["d_direction"] for r in swap_rows], [r["lost"] for r in swap_rows]]
        joint = ols(cols, y)
        slopes[k] = {"fewer": fit(arm_rows["fewer-contacts"], "lost", k), "raise": fit(arm_rows["raise-direction"], "d_direction", k),
                     "contact": fit(contact_rows, "lost", k), "direction": fit(direction_rows, "d_direction", k),
                     "joint": joint, "joint_r2": r_squared(cols, y, joint)}

    # ---- the predictions
    K = "linear_peak"
    d = lambda s, arm: mean(cells[(s, arm)], "d_" + K)
    lo_hi = lambda v: (0.5 * v, 2 * v)
    checks = []
    checks.append(("1. Raise direction error: Linear peak higher from each start", all(d(s, "raise-direction") > 0 for s in starts),
                   ", ".join("%+.2f" % d(s, "raise-direction") for s in starts) + " points"))
    checks.append(("2. Fewer contacts: Linear peak higher from each start", all(d(s, "fewer-contacts") > 0 for s in starts),
                   ", ".join("%+.2f" % d(s, "fewer-contacts") for s in starts) + " points"))
    jd, jc = rate[K]["joint"]
    raise_slope, fewer_slope = slopes[K]["raise"][0][1], slopes[K]["fewer"][0][1]
    checks.append(("3. Sizes within half and twice the joint fit: %.2f to %.2f points per degree, %.4f to %.4f per pair lost" % (lo_hi(jd) + lo_hi(jc)),
                   lo_hi(jd)[0] <= raise_slope <= lo_hi(jd)[1] and lo_hi(jc)[0] <= fewer_slope <= lo_hi(jc)[1],
                   "%.2f per degree over the raise arm, %.4f per pair lost over the fewer-contacts arm" % (raise_slope, fewer_slope)))
    bad, good = starts[-1], starts[0]
    checks.append(("4. Helping arms: both lower the Linear peak from the bad start; neither moves it by more than 0.5 points from the good start",
                   d(bad, "lower-direction") < 0 and d(bad, "more-contacts") < 0 and abs(d(good, "lower-direction")) <= 0.5 and abs(d(good, "more-contacts")) <= 0.5,
                   "bad start: lower direction %+.2f, more contacts %+.2f; good start: %+.2f, %+.2f"
                   % (d(bad, "lower-direction"), d(bad, "more-contacts"), d(good, "lower-direction"), d(good, "more-contacts"))))
    checks.append(("5. Together: in one fit over all layouts, both coefficients are positive", slopes[K]["joint"][1] > 0 and slopes[K]["joint"][2] > 0,
                   "%+.3f per degree and %+.4f per pair lost (R squared %.3f)" % (slopes[K]["joint"][1], slopes[K]["joint"][2], slopes[K]["joint_r2"])))
    against = all(d(s, "fewer-contacts") < 1 for s in starts)

    # ---------------------------------------------------------------- page
    P = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
         "<title>Contact test</title><style>%s</style></head><body><div class='viz-root'>" % (A.STYLE + STYLE)]
    P.append("<h1>Contact test: neighbour contact against direction error</h1><p>Is losing neighbour contact a cause of morph overlap of its "
             "own? Two arms change the number of map-neighbour pairs whose cells touch while mean direction error stays put; two arms change "
             "direction error while that number stays put. %d layouts from three starts on the Fixed NYU grid.</p>" % len(rows))
    P.append("<h2>The predictions</h2><p>Written in README.md before the morph scores of these layouts were seen.</p>"
             "<table><tr><th>Prediction</th><th>Held</th><th class='left'>Observed</th></tr>")
    for text, ok, seen in checks:
        P.append("<tr><td>%s</td><td class='%s'>%s</td><td class='left'>%s</td></tr>" % (E(text), "yes" if ok else "no", "yes" if ok else "no", E(seen)))
    P.append("</table><p>What would have counted against contact as a cause of its own (the fewer-contacts arm raising the Linear peak by less "
             "than 1 point): %s.</p>" % ("this is what happened" if against else "this did not happen"))

    P.append("<h2>What each arm did, and what followed</h2><p>The last layout of each run, mean of the three seeds. The three readings predict "
             "the Linear peak change from the measured changes with the rates of <code>../swap-test/</code>: %.2f points per degree if only "
             "direction error matters, %.3f per pair lost if only contact matters, and %.2f with %.3f if both do.</p>"
             % (rate[K]["direction"], rate[K]["contact"], jd, jc))
    P.append("<table class='arms'><tr><th>Start</th><th>Arm</th><th>Swaps</th><th>Direction error (deg)</th><th>Pairs that lost contact</th>"
             "<th>Linear peak (points)</th><th>If only direction</th><th>If only contact</th><th>If both</th>"
             "<th>Linear mean</th><th>Forsch peak</th><th>Forsch mean</th></tr>")
    for s in starts:
        f = first[s]
        P.append("<tr><td>%s</td><td>start</td><td>0</td><td>%.1f</td><td>%d in contact</td><td>%.2f%%</td><td></td><td></td><td></td><td>%.2f%%</td><td>%.2f%%</td><td>%.2f%%</td></tr>"
                 % (E(f["label"]), f["direction"], f["contacts"], f["linear_peak"], f["linear_mean"], f["forsch_peak"], f["forsch_mean"]))
        for arm in ARMS:
            rs = cells[(s, arm)]
            dd, lost = mean(rs, "d_direction"), mean(rs, "lost")
            P.append("<tr><td></td><td>%s</td><td>%s</td><td>%+.2f</td><td>%+.0f</td><td><b>%+.2f</b></td><td>%+.2f</td><td>%+.2f</td><td>%+.2f</td><td>%+.2f</td><td>%+.2f</td><td>%+.2f</td></tr>"
                     % (E(ARM_LABEL[arm]), "/".join(str(n) for n in sorted({r["swaps"] for r in rs})), dd, lost, mean(rs, "d_" + K),
                        rate[K]["direction"] * dd, rate[K]["contact"] * lost, mean(rs, "joint_" + K),
                        mean(rs, "d_linear_mean"), mean(rs, "d_forsch_peak"), mean(rs, "d_forsch_mean")))
    P.append("</table>")

    P.append("<h2>Overlap by number of swaps</h2><p>Mean of the three seeds; hover for the seeds. Orange arms change the contacts, blue arms "
             "change direction error. Filled marks and solid lines make the layout worse on that measure; hollow marks and dashed lines "
             "make it better.</p>" + legend())
    for k, lab in MEASURES[:2] + MEASURES[2:3]:
        lo, hi = min(r[k] for r in rows), max(r[k] for r in rows)
        P.append('<div class="figs three">')
        for s in starts:
            runs = {}
            for arm in ARMS:
                points = {0: [first[s][k]]}
                group = [r for r in swap_rows if r["start"] == s and r["arm"] == arm]
                seeds = {r["seed"] for r in group}
                for n in sorted({r["swaps"] for r in group}):
                    at = [r[k] for r in group if r["swaps"] == n]
                    if len(at) == len(seeds):
                        points[n] = at
                stopped = [r for r in cells[(s, arm)] if r["swaps"] not in points]
                if stopped:          # runs that stopped between checkpoints: one point at their mean
                    points[round(statistics.fmean(r["swaps"] for r in stopped))] = [r[k] for r in cells[(s, arm)]]
                runs[arm] = points
            P.append("<figure>%s</figure>" % S.lines_panel("%s: %s (%%)" % (first[s]["label"].capitalize(), lab), runs, [0] + steps, lo, hi))
        P.append("</div>")

    P.append("<h2>Each measure on its own</h2><p>Left: the two contact arms, where direction error stays within 0.25 degrees. Right: the two "
             "direction arms, where the number of pairs in contact does not change. The dashed line is the least-squares fit.</p>"
             + legend() + '<div class="figs two">')
    pts = [(r["lost"], r["d_" + K], r["arm"], r["id"]) for r in contact_rows]
    b, r_ = slopes[K]["contact"]
    P.append("<figure>%s<figcaption>Contact arms: %+.4f points per pair that lost contact (r %.2f); %+.4f over the fewer-contacts arm alone.</figcaption></figure>"
             % (S.scatter(pts, "Pairs that lost contact", "Change of Linear peak (points)", "Contacts change, direction error held", b[:2]), b[1], r_, fewer_slope))
    pts = [(r["d_direction"], r["d_" + K], r["arm"], r["id"]) for r in direction_rows]
    b, r_ = slopes[K]["direction"]
    P.append("<figure>%s<figcaption>Direction arms: %+.3f points per degree (r %.2f); %+.3f over the raise arm alone.</figcaption></figure></div>"
             % (S.scatter(pts, "Change of direction error (deg)", "Change of Linear peak (points)", "Direction error changes, contacts held", b[:2]), b[1], r_, raise_slope))

    P.append("<h2>Rates</h2><p>Per degree of direction error and per pair that lost contact. The earlier rates come from the %d layouts of "
             "<code>../swap-test/</code>, where the two changes went together (r %.2f); the others from this test.</p>"
             "<table><tr><th>Overlap</th><th>Earlier, joint fit: per degree</th><th>Here, direction arms</th><th>Here, all layouts</th>"
             "<th>Earlier, joint fit: per pair</th><th>Here, contact arms</th><th>Here, all layouts</th><th>R squared, all layouts</th></tr>"
             % (len(earlier), A.pearson(e_dir, e_lost)))
    for k, lab in MEASURES:
        P.append("<tr><td>%s</td><td>%+.3f</td><td>%+.3f</td><td>%+.3f</td><td>%+.4f</td><td>%+.4f</td><td>%+.4f</td><td>%.3f</td></tr>"
                 % (E(lab), rate[k]["joint"][0], slopes[k]["direction"][0][1], slopes[k]["joint"][1],
                    rate[k]["joint"][1], slopes[k]["contact"][0][1], slopes[k]["joint"][2], slopes[k]["joint_r2"]))
    P.append("</table>")
    P.append("<h2>Limits</h2><ul><li>Three starts and three seeds per arm; checkpoints of one run are not independent.</li>"
             "<li>The direction arms keep the number of pairs in contact, not the pairs themselves.</li>"
             "<li>The helping arms stop early from the better starts, so they move their measure less than the other arms do.</li>"
             "<li>One grid, the NYU cells.</li></ul>")
    P.append("<p class='muted'>Checks: direction error of make_contact_swaps.cjs and dir_mean of evaluate_layouts.py differ by at most %.1e "
             "degrees; pairs in contact and pairs_kept differ in %d layouts.</p>" % (worst_dir, count_mismatch))
    P.append("</div></body></html>")
    with open(os.path.join(OUT, "contact_test.html"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(P).replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>"))

    # console summary
    print("earlier rates (%d layouts, r of the two changes %.2f):" % (len(earlier), A.pearson(e_dir, e_lost)))
    for k, _ in MEASURES:
        print("   %-12s direction alone %+.3f/deg | contact alone %+.4f/pair | joint %+.3f/deg and %+.4f/pair" % (k, rate[k]["direction"], rate[k]["contact"], rate[k]["joint"][0], rate[k]["joint"][1]))
    for s in starts:
        f = first[s]
        print("%s (%s): direction %.2f, %d in contact | lin peak %.2f mean %.2f | forsch peak %.2f mean %.2f" % (
            s, f["label"], f["direction"], f["contacts"], f["linear_peak"], f["linear_mean"], f["forsch_peak"], f["forsch_mean"]))
        for arm in ARMS:
            rs = cells[(s, arm)]
            print("   %-16s swaps %-9s d_dir %+6.2f lost %+7.1f | lin peak %+.2f (only direction %+.2f, only contact %+.2f, both %+.2f) mean %+.2f | forsch peak %+.2f mean %+.2f" % (
                arm, "/".join(str(n) for n in sorted({r["swaps"] for r in rs})), mean(rs, "d_direction"), mean(rs, "lost"), mean(rs, "d_" + K),
                rate[K]["direction"] * mean(rs, "d_direction"), rate[K]["contact"] * mean(rs, "lost"), mean(rs, "joint_" + K),
                mean(rs, "d_linear_mean"), mean(rs, "d_forsch_peak"), mean(rs, "d_forsch_mean")))
    for k, _ in MEASURES:
        v = slopes[k]
        print("%-12s per pair lost: fewer arm %+.4f (r %.2f), contact arms %+.4f | per degree: raise arm %+.3f (r %.2f), direction arms %+.3f | all layouts %+.3f/deg and %+.4f/pair (R2 %.3f)" % (
            k, v["fewer"][0][1], v["fewer"][1], v["contact"][0][1], v["raise"][0][1], v["raise"][1], v["direction"][0][1], v["joint"][1], v["joint"][2], v["joint_r2"]))
    for text, ok, seen in checks:
        print("%s  %s  [%s]" % ("HELD  " if ok else "FAILED", text, seen))
    print("counts against contact as a cause of its own: %s" % ("yes" if against else "no"))
    print("checks: max |dir_mean - manifest| %.2e, contact count mismatches %d" % (worst_dir, count_mismatch))


if __name__ == "__main__":
    main()
