#!/usr/bin/env python3
"""District morph scores with every layout drawn at full size (touching hexes).

The morph overlap depends on the size the hexagons are drawn at. NYU, the two Meulemans district layouts
and the two fixed-* layouts are drawn at 11.5/12 of full size (the dashboard's own gutters), Paul's gen-*
layouts at full size. This puts every district layout, NYU included, at full size (radius = step / sqrt(3))
so their overlap can be compared like with like. Only the drawn radius changes; no cell moves.

Step 1 writes the layouts to import into index.html:

  python evidence/fullsize_layouts.py layouts [--out evidence/fullsize/layouts.json]

  It holds the six candidates of evidence/friday_layouts.json at full size, plus NYU (hex-layouts/data.json
  nyuTarget) twice: "nyu-fullsize" at full size and "nyu-asdrawn" at its original 11.5/12, a control.

Step 2 scores them in the morph page:

  node evidence/morph_scores.cjs evidence/fullsize/layouts.json evidence/fullsize/morph_raw.csv

Step 3 checks the control and writes the CSV that evaluate_layouts.py reads:

  python evidence/fullsize_layouts.py finish [--raw evidence/fullsize/morph_raw.csv] [--out evidence/fullsize/morph_scores.csv]

  It stops unless the control matches the page's built-in NYU: Linear rows equal in every column, Forsch rows
  equal in crossings and area and within 0.01 points of overlap. That shows the imported NYU is the same
  layout as the built-in one. Then it drops the built-in NYU and the control and
  renames nyu-fullsize to NYU.

Step 4 is the usual score sheet with these morph scores:

  python evidence/evaluate_layouts.py --morph evidence/fullsize/morph_scores.csv --all-full-size --out evidence/fullsize > evidence/fullsize/evaluate_layouts_output.txt

Standard library only; the same inputs always give the same bytes.
"""
import argparse, copy, csv, io, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(HERE, "fullsize")


def full_radius(step):
    return step / math.sqrt(3)


def nyu_candidate(target, cid, radius):
    """The nyuTarget of hex-layouts/data.json as an importable candidate."""
    grid = target["grid"]
    return {
        "rank": 0,
        "id": cid,
        "mode": "nyu-fixed",
        "description": "The dashboard's own layout (hex-layouts/data.json nyuTarget), drawn at %s." %
                       ("full size" if radius == full_radius(target["step"]) else "its original 11.5/12"),
        "parameters": {"shape": target["shape"]},
        "step": target["step"],
        "radius": radius,
        "grid": {"origin": list(grid["origin"]), "step": grid["step"], "shape": grid["shape"],
                 "basis": [list(b) for b in grid["basis"]]},
        "cells": [{"id": c["id"], "q": c["q"], "r": c["r"], "x": c["x"], "y": c["y"]}
                  for c in sorted(target["cells"], key=lambda c: c["id"])],
    }


def make_layouts(out):
    friday = json.load(open(os.path.join(HERE, "friday_layouts.json"), encoding="utf-8"))
    target = json.load(open(os.path.join(ROOT, "hex-layouts", "data.json"), encoding="utf-8"))["nyuTarget"]
    payload = {k: v for k, v in friday.items() if k != "candidates"}
    cands = [nyu_candidate(target, "nyu-fullsize", full_radius(target["step"])),
             nyu_candidate(target, "nyu-asdrawn", target["radius"])]
    for c in friday["candidates"]:
        c = copy.deepcopy(c)
        c["radius"] = full_radius(c["step"])
        if isinstance(c.get("pipeline"), dict) and "radiusRatio" in c["pipeline"]:
            c["pipeline"]["radiusRatio"] = 1
        cands.append(c)
    payload["candidates"] = cands
    payload["exportedCount"] = len(cands)
    payload["note"] = "Made by evidence/fullsize_layouts.py: every layout at full size, plus the nyu-asdrawn control."
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=1)
        fh.write("\n")
    for c in cands:
        print("%-30s step %8.4f radius %8.4f (%.4f of full)" % (c["id"], c["step"], c["radius"],
                                                               c["radius"] / full_radius(c["step"])))
    print("wrote %d candidates to %s" % (len(cands), os.path.relpath(out, ROOT)))


def finish(raw, out):
    with open(raw, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    header, body = rows[0], rows[1:]
    builtin = [r[1:] for r in body if r[0] == "NYU"]
    control = [r[1:] for r in body if r[0] == "nyu-asdrawn"]
    if not builtin or len(builtin) != len(control) or any(a[:2] != b[:2] for a, b in zip(builtin, control)):
        sys.exit("stopped: the nyu-asdrawn control does not have the built-in NYU's rows (%d vs %d)"
                 % (len(builtin), len(control)))
    lin = [(a, b) for a, b in zip(builtin, control) if a[0] == "linear"]
    frs = [(a, b) for a, b in zip(builtin, control) if a[0] == "forsch"]
    if any(a != b for a, b in lin):
        sys.exit("stopped: the nyu-asdrawn control's Linear rows differ from the built-in NYU's")
    worst = max(abs(float(a[2]) - float(b[2])) for a, b in frs)
    if worst > 0.01 or any(a[3:] != b[3:] for a, b in frs):
        sys.exit("stopped: the nyu-asdrawn control's Forsch rows differ from the built-in NYU's (overlap by up to %.3f)" % worst)
    print("control check: nyu-asdrawn equals the built-in NYU in all %d Linear rows; in the %d Forsch rows crossings and "
          "area are equal and overlap differs by at most %.3f points (the imported layout recomputes the Forsch slide "
          "and scale, so the raster rounds a few pixels differently)" % (len(lin), len(frs), worst))
    kept = []
    for r in body:
        if r[0] in ("NYU", "nyu-asdrawn"):
            continue
        kept.append(["NYU"] + r[1:] if r[0] == "nyu-fullsize" else r)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(header) + "\n")
        for r in kept:
            fh.write(",".join(r) + "\n")
    peaks = {}
    for r in kept:
        key = (r[0], r[1])
        peaks[key] = max(peaks.get(key, 0.0), float(r[3]))
    for (lay, mode), v in sorted(peaks.items()):
        print("%-30s %-7s overlap peak %.1f%%" % (lay, mode, v))
    print("wrote %d rows to %s" % (len(kept), os.path.relpath(out, ROOT)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("layouts")
    a.add_argument("--out", default=os.path.join(OUT_DIR, "layouts.json"))
    b = sub.add_parser("finish")
    b.add_argument("--raw", default=os.path.join(OUT_DIR, "morph_raw.csv"))
    b.add_argument("--out", default=os.path.join(OUT_DIR, "morph_scores.csv"))
    args = ap.parse_args()
    if args.cmd == "layouts":
        make_layouts(args.out)
    else:
        finish(args.raw, args.out)


if __name__ == "__main__":
    main()
