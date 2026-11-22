#!/usr/bin/env python3
"""Draws one layout candidate as an SVG, one hexagon per region, coloured by state.

  python evidence/draw_layout_svg.py LAYOUT.json --regions REGIONS.json [--candidate ID] --out OUT.svg

LAYOUT.json is a hex-layout-lab-v2 file; the first candidate is drawn unless --candidate names one.
REGIONS.json gives each region's state (evidence/data/county_regions.json for counties,
hex-layouts/data.json for districts). Hovering a hexagon shows its region id and state.
Standard library only; the same input always gives the same bytes.
"""
import argparse, colorsys, json, math

SQRT3 = math.sqrt(3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layout")
    ap.add_argument("--regions", required=True)
    ap.add_argument("--candidate")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    regions = json.load(open(args.regions, encoding="utf-8"))["regions"]
    state = {r["id"]: r["state"] for r in regions}
    cands = json.load(open(args.layout, encoding="utf-8"))["candidates"]
    cand = next((c for c in cands if c["id"] == args.candidate), None) if args.candidate else cands[0]
    if cand is None:
        raise SystemExit("no candidate %r in %s" % (args.candidate, args.layout))

    grid = cand["grid"]
    ox, oy = grid["origin"]
    step, shape = grid["step"], grid["shape"]
    # Same lattice as layout-import.js: flat-side has its neighbours left and right (pointy-top hexagons),
    # flat-base has them above and below (flat-top hexagons).
    if shape == "flat-side":
        basis, angles = [(step, 0.0), (step / 2, SQRT3 * step / 2)], (-90, -30, 30, 90, 150, 210)
    elif shape == "flat-base":
        basis, angles = [(SQRT3 * step / 2, step / 2), (0.0, step)], (0, 60, 120, 180, 240, 300)
    else:
        raise SystemExit("unknown hex shape %r" % shape)
    rad = step / SQRT3

    states = sorted(set(state.values()))
    colour = {}
    for i, st in enumerate(states):
        r, g, b = colorsys.hls_to_rgb((i * 0.618034) % 1, 0.62, 0.45)
        colour[st] = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))

    hexes = []
    for c in sorted(cand["cells"], key=lambda c: c["id"]):
        x = ox + c["q"] * basis[0][0] + c["r"] * basis[1][0]
        y = oy + c["q"] * basis[0][1] + c["r"] * basis[1][1]
        pts = " ".join("%.2f,%.2f" % (x + rad * math.cos(math.radians(a)), y + rad * math.sin(math.radians(a)))
                       for a in angles)
        hexes.append((x, y, pts, c["id"], state[c["id"]]))

    xs, ys = [h[0] for h in hexes], [h[1] for h in hexes]
    x0, x1 = min(xs) - 2 * rad, max(xs) + 2 * rad
    y0, y1 = min(ys) - 2 * rad - 30, max(ys) + 2 * rad
    w, h = x1 - x0, y1 - y0
    params = ", ".join("%s %s" % kv for kv in sorted(cand.get("parameters", {}).items()))
    title = "%s: %d regions%s. Colour = state." % (cand["id"], len(hexes), " (%s)" % params if params else "")
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.1f %.1f %.1f %.1f" width="%d" height="%d">'
           % (x0, y0, w, h, int(w * 1.5), int(h * 1.5)),
           '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff"/>' % (x0, y0, w, h),
           '<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="14">%s</text>' % (x0 + 6, y0 + 20, title)]
    for _, _, pts, rid, st in hexes:
        out.append('<polygon points="%s" fill="%s" stroke="#fff" stroke-width="0.6"><title>%s %s</title></polygon>'
                   % (pts, colour[st], rid, st))
    out.append("</svg>")
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")
    print("drew %d regions of %s to %s" % (len(hexes), cand["id"], args.out))


if __name__ == "__main__":
    main()
