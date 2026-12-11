#!/usr/bin/env python3
"""Writes the console commands that remove the OLD coaster/station blocks which the new pier pieces will not overwrite.
Old = the original build kept in tools/coaster_orig (byte-identical to what is deployed: pier_0_0..pier_1_1 md5 match /var/tmp/pier_fix and the live cmp after fix1 had bad=0); new = the current tools/ build.
A cell is cleared when the old scene has a block there that came from coaster() or station() and the new scene leaves the cell untouched (void): the new pieces overwrite everything else themselves.
usage: PYTHONPATH=pylibs python3 coaster_clear.py <outdir>   -> <outdir>/clear_cmds.txt (tools/apply_fix.sh format: AREA ... ENDAREA around the fill commands) + prints the counts"""
import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import coaster_clearance as C

def scene_cells(old):
    sc, ROLE, data, BB = C.build_scene(old=old, out="/var/tmp/coaster/_clr_" + ("old" if old else "new"))
    touched = set()
    for (i, j), s in sc.t.items():
        arr = np.array(s.cells, np.int64).reshape(s.sx, s.sy, s.sz)
        for (x, y, z) in np.argwhere(arr >= 0): touched.add((int(x) + sc.x1 + i * sc.P, int(y) + sc.y0, int(z) + sc.z1 + j * sc.P))
    return ROLE, touched

def boxes(cells):
    """greedy merge of a cell set into axis-aligned boxes: runs along z, then merged along x, then along y"""
    byrun = {}
    runs = []
    for (x, y, z) in sorted(cells, key=lambda c: (c[1], c[0], c[2])):
        if runs and runs[-1][0] == x and runs[-1][1] == y and runs[-1][3] == z - 1: runs[-1][3] = z
        else: runs.append([x, y, z, z])
    # merge along x: same y and same z-range, consecutive x
    d = {}
    for (x, y, z1, z2) in runs: d.setdefault((y, z1, z2), []).append(x)
    rects = []
    for (y, z1, z2), xs in d.items():
        xs.sort(); a = xs[0]; b = xs[0]
        for x in xs[1:]:
            if x == b + 1: b = x
            else: rects.append([a, b, y, z1, z2]); a = b = x
        rects.append([a, b, y, z1, z2])
    # merge along y: same x-range and z-range, consecutive y
    d2 = {}
    for (x1, x2, y, z1, z2) in rects: d2.setdefault((x1, x2, z1, z2), []).append(y)
    out = []
    for (x1, x2, z1, z2), ys in d2.items():
        ys.sort(); a = b = ys[0]
        for y in ys[1:]:
            if y == b + 1: b = y
            else: out.append((x1, a, z1, x2, b, z2)); a = b = y
        out.append((x1, a, z1, x2, b, z2))
    return sorted(out, key=lambda b: (b[1], b[0], b[2]))

_BED = None
def bed_top(x, z):
    """sea-bed top estimate; cells hidden by the old concrete support columns when the bed was scanned (value 27 = unknown) take the median of the known cells within 3 blocks"""
    global _BED
    import json
    if _BED is None: _BED = json.load(open(os.path.join(HERE, "pier_seabed.json")))
    b = _BED
    def get(i, j): return b["bed"][j][i] if 0 <= i < b["nx"] and 0 <= j < b["nz"] else 27
    i, j = x - b["x1"], z - b["z1"]; v = get(i, j)
    if v != 27: return v
    known = sorted(get(i + a, j + c) for a in range(-3, 4) for c in range(-3, 4) if get(i + a, j + c) != 27)
    return known[len(known) // 2] if known else 27

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    role_o, touched_o = scene_cells(True); role_n, touched_n = scene_cells(False)
    old_cells = {c for c, r in role_o.items() if r in ("coaster", "station")}
    clear = {c for c in old_cells if c not in touched_n}
    # what to put back: y >= 63 air; sea (y <= 62) above the sea bed water; inside the sea bed (old support columns started at y40) stone
    SEA = 62
    kinds = {"air": set(), "water": set(), "stone": set()}
    for (x, y, z) in clear:
        if y > SEA: kinds["air"].add((x, y, z))
        elif y > bed_top(x, z): kinds["water"].add((x, y, z))
        else: kinds["stone"].add((x, y, z))
    xs = [c[0] for c in clear]; zs = [c[2] for c in clear]; ys = [c[1] for c in clear]
    lines = ["# clears the old Leviathan coaster + old station blocks that the new pier pieces (pier_<i>_<j>) do not overwrite; run BEFORE placing the new pier pieces (tools/apply_fix.sh format)",
             "# air above the sea (y>=63), water for old support columns standing in the sea (y<=62), stone where an old column was sunk into the sea bed (bed heights from tools/pier_seabed.json)"]
    nb = 0; area = "AREA %d %d %d %d" % (min(xs) - 4, min(zs) - 4, max(xs) + 4, max(zs) + 4)
    lines.append(area)
    for blk in ("air", "water", "stone"):
        for (x1, y1, z1, x2, y2, z2) in boxes(kinds[blk]):
            assert (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1) <= 32768
            lines.append("fill %d %d %d %d %d %d %s" % (x1, y1, z1, x2, y2, z2, blk)); nb += 1
    lines.append("ENDAREA")
    lines.insert(2, "# %d cells in %d fill commands: air %d, water %d, stone %d; x %d..%d y %d..%d z %d..%d" % (len(clear), nb, len(kinds["air"]), len(kinds["water"]), len(kinds["stone"]), min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    open(os.path.join(out, "clear_cmds.txt"), "w").write("\n".join(lines) + "\n")
    print("old coaster+station cells:", len(old_cells), "| to clear (new scene leaves them untouched):", len(clear), "in", nb, "fill commands | air", len(kinds["air"]), "water", len(kinds["water"]), "stone", len(kinds["stone"]), "| bbox x %d..%d y %d..%d z %d..%d" % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
