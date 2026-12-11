#!/usr/bin/env python3
"""Manager overlap analysis between staged packs and already-placed packs.
Semantics: a later `structure load` overwrites every NON-VOID cell (air included) of its box.
Reports, for ordered pairs (EARLIER, LATER): cells where EARLIER has content (not air/water/void) and LATER is non-void with a different block name."""
import sys, os, re, collections, pickle
sys.path.insert(0, "/home/jeremy/mc-bedrock/tools")
import numpy as np
import tour_obst as T

TOOLS = "/home/jeremy/mc-bedrock/tools"
def cmds(path):
    out = []
    if not os.path.exists(path): return out
    for line in open(path):
        m = re.match(r"\s*structure load (?:cw:)?(\S+) (-?\d+) (-?\d+) (-?\d+)", line)
        if m: out.append((m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))))
    return out

# family -> (struct dir, place_cmds)
FAM = {
    # already live (deployed)
    "settle":   (TOOLS + "/lab-extra-packs/cw_set/structures/cw", TOOLS + "/lab-extra-packs/cw_set/place_cmds.txt"),
    "metro":    (TOOLS + "/lab-extra-packs/cw_city/structures/cw", TOOLS + "/lab-extra-packs/cw_city/place_cmds.txt"),
    "harbor":   ("/var/tmp/harbor_pack/structures/cw", "/var/tmp/harbor_pack/place_cmds.txt"),
    "atlantis": ("/var/tmp/atl3_pack/structures/cw", "/var/tmp/atl3_pack/place_cmds.txt"),
    "deepholm": ("/var/tmp/deepholm_pack2/structures/cw", "/var/tmp/deepholm_pack2/place_cmds.txt"),
    "ports":    ("/var/tmp/ports_pack/structures/cw", "/var/tmp/ports_pack/place_cmds.txt"),
    "sunscar":  ("/var/tmp/sun_pack2/structures/cw", "/var/tmp/sun_pack2/place_cmds.txt"),
    "verdant":  ("/var/tmp/vrd_pack/structures/cw", "/var/tmp/vrd_pack/place_cmds.txt"),
    "pier_old": ("/var/tmp/pier_fix/structures/cw", "/var/tmp/pier_fix/place_cmds.txt"),
    # staged by the nine agents
    "N_pier_v2":   ("/var/tmp/pier_v2/structures/cw", "/var/tmp/pier_v2/place_cmds.txt"),
    "N_harbor_fix": ("/var/tmp/fix_harbor-pier/structures/cw", "/var/tmp/fix_harbor-pier/place_cmds.txt"),
    "N_maze":      ("/var/tmp/maze_pack/structures/cw", "/var/tmp/maze_pack/place_cmds.txt"),
    "N_tour":      ("/var/tmp/tour_pack/structures/cw", "/var/tmp/tour_pack/place_cmds.txt"),
    "N_pandora":   ("/var/tmp/pan_pack2/structures/cw", "/var/tmp/pan_pack2/place_cmds.txt"),
    "N_islands":   ("/var/tmp/fix_islands/structures/cw", "/var/tmp/fix_islands/place_cmds.txt"),
    "N_deepatl":   ("/var/tmp/fix_deep-atlantis/structures/cw", "/var/tmp/fix_deep-atlantis/place_cmds.txt"),
}
class P: pass
_cache = {}
def load(fam):
    if fam in _cache: return _cache[fam]
    d, c = FAM[fam]; lst = []
    for name, x, y, z in cmds(c):
        path = d + "/" + name + ".mcstructure"
        if not os.path.exists(path):
            alt = TOOLS + "/lab-extra-packs/cw_set/structures/cw/" + name + ".mcstructure"
            alt2 = TOOLS + "/lab-extra-packs/cw_city/structures/cw/" + name + ".mcstructure"
            path = alt if os.path.exists(alt) else (alt2 if os.path.exists(alt2) else path)
        if not os.path.exists(path): print("MISSING", fam, name, path); continue
        sx, sy, sz, solid, idx, pal = T.load_struct(path)
        p = P(); p.fam, p.name, p.x, p.y, p.z, p.sx, p.sy, p.sz = fam, name, x, y, z, sx, sy, sz
        p.idx = idx; p.pal = pal; p.solid = solid; lst.append(p)
    _cache[fam] = lst
    return lst

def overlap(p, q):
    x0, x1 = max(p.x, q.x), min(p.x + p.sx, q.x + q.sx)
    y0, y1 = max(p.y, q.y), min(p.y + p.sy, q.y + q.sy)
    z0, z1 = max(p.z, q.z), min(p.z + p.sz, q.z + q.sz)
    if x0 >= x1 or y0 >= y1 or z0 >= z1: return None
    return x0, x1, y0, y1, z0, z1

def sub(p, b):
    x0, x1, y0, y1, z0, z1 = b
    return (p.idx[x0 - p.x:x1 - p.x, y0 - p.y:y1 - p.y, z0 - p.z:z1 - p.z],
            p.solid[x0 - p.x:x1 - p.x, y0 - p.y:y1 - p.y, z0 - p.z:z1 - p.z])

def names(p, idx):
    arr = np.array([n.replace("minecraft:", "") for n in p.pal] + ["void"], dtype=object)
    return arr[idx]       # idx == -1 -> last entry "void"

def pair(early, late, show=6):
    """cells where early has content and late is non-void and a different block"""
    tot = 0; wipe_air = 0; repl = 0; per = collections.Counter(); ex = []; kinds = collections.Counter(); boxes = {}
    for p in early:
        for q in late:
            b = overlap(p, q)
            if not b: continue
            ip, sp = sub(p, b); iq, sq = sub(q, b)
            np_, nq = names(p, ip), names(q, iq)
            diff = sp & (iq >= 0) & (np_ != nq)
            n = int(diff.sum())
            if not n: continue
            tot += n
            w = int((diff & ~sq).sum()); wipe_air += w; repl += n - w
            per[(p.name, q.name)] += n
            xs, ys, zs = np.nonzero(diff)
            bb = (int(xs.min()) + b[0], int(xs.max()) + b[0], int(ys.min()) + b[2], int(ys.max()) + b[2], int(zs.min()) + b[4], int(zs.max()) + b[4])
            boxes[(p.name, q.name)] = bb
            kk = collections.Counter(zip(np_[diff].tolist(), nq[diff].tolist()))
            kinds.update(kk)
    return tot, wipe_air, repl, per, kinds, boxes

if __name__ == "__main__":
    pass
