#!/usr/bin/env python3
"""Repair of blocks that were placed under Java names (see JAVA_NAMES in mcstruct.py): the world then holds "unknown" placeholders.
Reads every installed structure piece + the positions the pieces were placed at (grep of `structure load` lines) and writes out/names_BP:
`scriptevent names:fix` walks over all positions and replaces a block ONLY if the placeholder is still there; `names:check` only counts.
usage: names_build.py [<behavior_packs dir>]"""
import collections, glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [B + "/tools", B + "/tools/castle"]
import lost
from mcstruct import JAVA_NAMES
PACKS = sys.argv[1] if len(sys.argv) > 1 else B + "/server/behavior_packs"; VERSION = [1, 0, 0]
txt = subprocess.run(["grep", "-rhoE", "--include=*.txt", "--include=*.json", "--include=*.py", "--include=*.sh", "--include=*.md", "structure load [a-z_]+:[a-z0-9_]+ -?[0-9]+ -?[0-9]+ -?[0-9]+", B + "/tools", B + "/fixes", B + "/reports", PACKS], capture_output=True, text=True).stdout
pos = collections.defaultdict(set)
for l in txt.split("\n"):
    m = re.match(r"structure load [a-z_]+:(\S+) (-?\d+) (-?\d+) (-?\d+)", l)
    if m: pos[m[1]].add(tuple(int(v) for v in m.groups()[1:]))
kinds, cell, lostp, conflict = [], {}, set(), 0
for f in sorted(glob.glob(PACKS + "/*/structures/**/*.mcstructure", recursive=True)):
    D = lost.nbt(open(f, "rb").read()); sx, sy, sz = D["size"]; pal = D["structure"]["palette"]["default"]["block_palette"]; c = D["structure"]["block_indices"][0]
    bad = {i: q for i, q in enumerate(pal) if q["name"][10:] in JAVA_NAMES}
    if not bad: continue
    nm = os.path.basename(f)[:-12]
    if nm not in pos: lostp.add(nm); continue
    for i, v in enumerate(c):
        if v not in bad: continue
        q = bad[v]; k = [q["name"][10:], JAVA_NAMES[q["name"][10:]], q["states"]]
        if k not in kinds: kinds.append(k)
        for x, y, z in pos[nm]:
            p = (x + i // (sy * sz), y + i // sz % sy, z + i % sz); n = kinds.index(k); conflict += cell.get(p, n) != n; cell[p] = n
area = collections.defaultdict(list)
for (x, y, z), n in sorted(cell.items()): area[f"{x // 160} {z // 160}"] += [x, y, z, n]
R = H + "/out/names_BP"; os.makedirs(R + "/scripts", exist_ok=True)
json.dump({"format_version": 2, "header": {"name": "Block name repair", "description": "Replaces placeholder blocks by the right ones. Made locally.", "uuid": "c2d9a5f0-61b4-4a0e-9f2b-7be0418d5a01", "version": VERSION, "min_engine_version": [1, 26, 0]},
           "modules": [{"type": "script", "language": "javascript", "uuid": "c2d9a5f0-61b4-4a0e-9f2b-7be0418d5a02", "version": VERSION, "entry": "scripts/names.js"}], "dependencies": [{"module_name": "@minecraft/server", "version": "2.10.0"}]}, open(R + "/manifest.json", "w"))
open(R + "/scripts/data.js", "w").write("export const KINDS = " + json.dumps(kinds) + ";\nexport const AREAS = " + json.dumps(area, separators=(",", ":")) + ";\n")
open(R + "/scripts/names.js", "w").write(open(H + "/names.js").read())
print("positions", len(cell), "areas", len(area), "kinds", len(kinds), "conflicts", conflict, "pieces without a position", sorted(lostp))
