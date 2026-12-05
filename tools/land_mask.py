"""Land mask of the world for runtime spawn points (Traces ring_gen). One file, rules/land_mask.json, written by hand from the
game's heightmap (read only; the file is outside the repo, so the mask is baked once and tracked):
    python -I -X utf8 tools/land_mask.py [path to fullmap.tif]

Heightmap: fullmap.tif, 16385 x 16385 uint16, 18 units per pixel, origin -147456 on both axes (row = z, column = x), checked on the
Castaway start (64742, 74758): height 2488. Sea: a pixel at or under SEA_H (0 is the deep sea clamp, 29 % of the map is under 50;
the 377 world_ref towns lie at 0 only for three drowned ruins; 300 also drops the shore flats). A cell of CELL pixels (576 units) is
land when at least LAND_SHARE of its pixels are above SEA_H. Rows are strings of hex, 4 cells a digit, the first cell the high bit.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as _kp  # noqa: E402
DEFAULT = os.path.join(_kp.GAME, "data", "newland", "land", "fullmap.tif")
OUT = os.path.join(ROOT, "rules", "land_mask.json")
UPP, ORIGIN, CELL, SEA_H, LAND_SHARE = 18, -147456, 32, 300, 0.85


def bake(path):
    Image.MAX_IMAGE_PIXELS = None
    a = np.array(Image.open(path))
    n = a.shape[0] // CELL
    land = (a[:n * CELL, :n * CELL] > SEA_H).reshape(n, CELL, n, CELL).mean(axis=(1, 3)) >= LAND_SHARE
    rows = []
    for r in range(n):
        bits = "".join("1" if v else "0" for v in land[r])
        bits += "0" * (-len(bits) % 4)
        rows.append("".join("%x" % int(bits[i:i + 4], 2) for i in range(0, len(bits), 4)))
    return {"cell": CELL * UPP, "origin": ORIGIN, "n": n, "sea_h": SEA_H, "land_share": LAND_SHARE, "rows": rows,
            "land_cells": int(land.sum())}


if __name__ == "__main__":
    d = bake(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, separators=(",", ":"))
    print(OUT, d["n"], "cells,", d["land_cells"], "land")
