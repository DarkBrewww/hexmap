#!/usr/bin/env python3
# Data for county_morph.html: the county outlines and the county hex layouts in one script file.
#
#   python evidence/build_county_morph_data.py [LAYOUTS.json ...] [--out FILE]
#
# Defaults: layouts evidence/data/county_generated_default.json and
# evidence/data/county_meulemans_layouts.json, output evidence/data/county_morph_data.js.
# Reads:  evidence/data/county_regions.json (made by evidence/build_county_regions.py) and the
#         hex-layout-lab-v2 layout files (grid {origin, step, shape}, cells [{id, q, r}]).
# Writes: one line, window.COUNTY_MORPH_DATA = {...}; as compact JSON with a fixed key order:
#   inputs   path and sha256 of the regions file and of each layout file
#   groups   {mainland, alaska, hawaii}: sorted county ids of each group in the regions file
#   regions  sorted by id, {id, name, state, center, neighbors, rings}; rings are copied unrounded,
#            so the morph's t = 0 frame is exactly the regions file
#   layouts  per candidate {id, shape, step, radius, cells: [[id, q, r, x, y]]}, cells sorted by id.
#            x, y are the cell centre in screen units, on the same lattice as layout_from in
#            evidence/evaluate_layouts.py (origin + step * (q * u + r * v), BASIS u, v there).
#            radius is step / sqrt(3): touching hexes, as hex-layouts/engine.js draws them.
# Exits non-zero when a layout misses a county, has a county the regions file doesn't, or puts
# two counties in one cell. Standard library only; rerunning gives the same bytes.
import argparse, hashlib, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SQRT3 = math.sqrt(3)
REGIONS = os.path.join(HERE, "data", "county_regions.json")
DEFAULT_LAYOUTS = [os.path.join(HERE, "data", "county_generated_default.json"),
                   os.path.join(HERE, "data", "county_meulemans_layouts.json")]
BASIS = {"flat-side": ((1.0, 0.0), (0.5, SQRT3 / 2)),       # as in evaluate_layouts.py
         "flat-base": ((SQRT3 / 2, 0.5), (0.0, 1.0))}


def rel(path):
    return os.path.relpath(os.path.abspath(path), ROOT).replace(os.sep, "/")


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def layout_cells(cand, ids, name):
    grid = cand["grid"]
    shape, step, origin = grid["shape"], float(grid["step"]), grid["origin"]
    if shape not in BASIS:
        sys.exit("%s: unsupported hex orientation %r" % (name, shape))
    u, v = BASIS[shape]
    cells, seen = {}, set()
    for c in cand["cells"]:
        q, r = int(c["q"]), int(c["r"])
        if (q, r) in seen:
            sys.exit("%s: two counties share cell (%d, %d)" % (name, q, r))
        if c["id"] in cells:
            sys.exit("%s: county %s appears twice" % (name, c["id"]))
        seen.add((q, r))
        lx, ly = q * u[0] + r * v[0], q * u[1] + r * v[1]
        cells[c["id"]] = [c["id"], q, r, origin[0] + step * lx, origin[1] + step * ly]
    missing = sorted(set(ids) - set(cells))
    extra = sorted(set(cells) - set(ids))
    if missing:
        sys.exit("%s: %d counties have no cell, e.g. %s" % (name, len(missing), " ".join(missing[:5])))
    if extra:
        sys.exit("%s: %d cells are for ids not in the regions file, e.g. %s" % (name, len(extra), " ".join(extra[:5])))
    return {"id": cand["id"], "shape": shape, "step": step, "radius": step / SQRT3,
            "cells": [cells[i] for i in sorted(cells)]}


def main():
    ap = argparse.ArgumentParser(description="Build evidence/data/county_morph_data.js for county_morph.html")
    ap.add_argument("layouts", nargs="*", default=DEFAULT_LAYOUTS)
    ap.add_argument("--out", default=os.path.join(HERE, "data", "county_morph_data.js"))
    args = ap.parse_args()

    data = json.load(open(REGIONS, encoding="utf-8"))
    regions = sorted(data["regions"], key=lambda r: r["id"])
    ids = [r["id"] for r in regions]
    if len(set(ids)) != len(ids):
        sys.exit("duplicate county ids in " + REGIONS)
    groups = {}
    for g in data["groups"]:
        groups[g["id"]] = sorted(r["id"] for r in g["regions"])
    for key in ("mainland", "alaska", "hawaii"):
        if key not in groups:
            sys.exit("no %s group in %s" % (key, REGIONS))

    layouts, inputs = [], {"regions": {"path": rel(REGIONS), "sha256": sha256(REGIONS)}, "layouts": []}
    for path in args.layouts:
        payload = json.load(open(path, encoding="utf-8"))
        if payload.get("format") != "hex-layout-lab-v2":
            sys.exit(path + " is not a hex-layout-lab-v2 export")
        inputs["layouts"].append({"path": rel(path), "sha256": sha256(path)})
        for cand in payload["candidates"]:
            layouts.append(layout_cells(cand, ids, cand["id"]))
    if len({l["id"] for l in layouts}) != len(layouts):
        sys.exit("two layouts share an id")

    out = {
        "format": "county-morph-data-v1",
        "builtBy": "evidence/build_county_morph_data.py",
        "inputs": inputs,
        "groups": {k: groups[k] for k in ("mainland", "alaska", "hawaii")},
        "regions": [{"id": r["id"], "name": r["name"], "state": r["state"], "center": r["center"],
                     "neighbors": r["neighbors"], "rings": r["rings"]} for r in regions],
        "layouts": layouts,
    }
    text = "window.COUNTY_MORPH_DATA = " + json.dumps(out, separators=(",", ":"), ensure_ascii=True,
                                                     allow_nan=False) + ";\n"
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

    print("counties %d" % len(regions))
    print("groups %s" % ", ".join("%s %d" % (k, len(v)) for k, v in out["groups"].items()))
    no_rings = [r["id"] for r in regions if not r["rings"]]
    print("no rings %d: %s" % (len(no_rings), " ".join(no_rings)))
    for l in layouts:
        print("%s: cells %d, step %.3f, radius %.3f, %s" % (l["id"], len(l["cells"]), l["step"], l["radius"], l["shape"]))
    print("wrote %s, %d bytes" % (rel(args.out), len(text.encode("utf-8"))))


if __name__ == "__main__":
    main()
