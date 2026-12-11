#!/usr/bin/env python3
"""Cruise infrastructure: (1) the sea channel (dredged routes + berths + rotation squares + the sandbar islet), (2) Harbor Cruise Terminal (approach pier + terminal hall + berth wharf + gangway),
(3) the gangways at Sandport and Port Liana.  usage: ports_build.py <outdir> -> structures/cw/chan_*.mcstructure + port_*.mcstructure, place_cmds.txt, ship_route.json
Berth poses (ship centre cell, orientation): Harbor (-134, 256, 1)  Port Liana (190, 372, 0)  Sandport (330, 386, 0).  Ship doors: both sides at the centre, 3 wide."""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S, ship_route as R
from bldg import stair, slab

G = 63
BERTHS = {"harbor": (-134, 256, 1), "liana": (190, 372, 0), "sandport": (330, 386, 0)}

def route_ops(path):
    """waypoint list [(x,z,o),...] -> ops [{'op':'move','dir':'E','n':16} | {'op':'rot','d':1}]"""
    ops = []
    for a, b in zip(path, path[1:]):
        if a[:2] == b[:2]:
            d = (b[2] - a[2]) % 4
            if d == 1: ops.append({"op": "rot", "d": 1})
            elif d == 3: ops.append({"op": "rot", "d": -1})
            elif d == 2: ops += [{"op": "rot", "d": 1}, {"op": "rot", "d": 1}]
        else:
            dx, dz = b[0] - a[0], b[1] - a[1]
            if dx: ops.append({"op": "move", "dir": "E" if dx > 0 else "W", "n": abs(dx)})
            else: ops.append({"op": "move", "dir": "S" if dz > 0 else "N", "n": abs(dz)})
    out = []
    for o in ops:                                                                          # merge consecutive moves in the same direction
        if out and o["op"] == "move" and out[-1]["op"] == "move" and out[-1]["dir"] == o["dir"]: out[-1]["n"] += o["n"]
        else: out.append(dict(o))
    return out

def gangway(sc, x, z, axis, sgn, w=5):
    """bridge over the 1-block gap between the quay and the ship: axis 'x' = the gap cell column x runs along z (ship to the east/west) ... axis 'z' = gap row z (ship to the north/south).
    sgn = direction from the quay towards the ship (+1/-1)."""
    r = w // 2
    for t in range(-r, r + 1):
        xx, zz = (x, z + t) if axis == "x" else (x + t, z)
        sc.set(xx, G, zz, "spruce_planks")
        if abs(t) <= 1:
            asc = {("x", 1): "E", ("x", -1): "W", ("z", 1): "S", ("z", -1): "N"}[(axis, sgn)]
            sc.set(xx, G + 1, zz, stair("spruce", asc))
        if abs(t) == r:
            sc.fill(xx, G + 1, zz, xx, G + 2, zz, "spruce_fence")
            # a few quay-side posts
            qx, qz = (xx - sgn, zz) if axis == "x" else (xx, zz - sgn)
            sc.fill(qx, G + 1, qz, qx, G + 3, qz, "spruce_fence"); sc.set(qx, G + 4, qz, 'lantern ["hanging"=false]')

def terminal(sc, rng):
    """Harbor Cruise Terminal: approach pier (z 206..215, x -168..-149), terminal hall on it, berth wharf (x -149..-145, z 206..306), bollards and lamps"""
    PL = "spruce_planks"
    for x in range(-168, -144):
        for z in range(206, 216):
            sc.set(x, G, z, "dark_oak_planks" if (x // 2 + z) % 2 else PL)
            if x % 6 == 0 and z in (206, 215): sc.fill(x, S.seafloor(x, z) - 2 if S.seafloor(x, z) else 40, z, x, G - 1, z, "stripped_spruce_log")
    for x in range(-149, -144):
        for z in range(206, 307):
            sc.set(x, G, z, "stone_bricks" if (x + z) % 9 else "smooth_stone"); sc.fill(x, G + 1, z, x, G + 6, z, "air")
            if (x in (-149, -145)) and z % 6 == 0:
                fl = S.seafloor(x, z) or 45; sc.fill(x, max(24, fl - 2), z, x, G - 1, z, "stripped_spruce_log")
    for z in range(216, 307, 10):
        if abs(z - 256) > 3: sc.fill(-145, G + 1, z, -145, G + 1, z, "cobblestone_wall"); sc.fill(-145, G + 2, z, -145, G + 2, z, 'lantern ["hanging"=false]')            # (none in front of the gangway)
    for z in range(222, 307, 6): sc.fill(-149, G + 1, z, -149, G + 3, z, "spruce_fence"); sc.set(-149, G + 4, z, 'lantern ["hanging"=false]')
    # terminal hall x -166..-152, z 207..214 (8 deep), 5 high, glass front towards the sea
    for x in range(-166, -151):
        for z in range(207, 215):
            e = x in (-166, -152) or z in (207, 214)
            for y in range(G + 1, G + 6): sc.set(x, y, z, ("white_concrete" if (y in (G + 1, G + 4, G + 5) or x % 4 == 0 or x in (-166, -152)) else "light_blue_stained_glass") if e else "air")
            sc.set(x, G + 6, z, "red_wool" if ((x + 166) // 2) % 2 else "white_wool")
    for z in (209, 210, 211, 212): 
        for y in (G + 1, G + 2, G + 3): sc.set(-152, y, z, "air"); sc.set(-166, y, z, "air")
    for x in range(-164, -153, 3):
        sc.fill(x, G + 1, 208, x, G + 1, 208, "spruce_planks"); sc.set(x, G + 2, 208, "spruce_slab")
        sc.set(x + 1, G + 1, 212, stair("spruce", "N")); sc.set(x + 2, G + 1, 212, stair("spruce", "N"))
        sc.set(x, G + 5, 210, 'lantern ["hanging"=true]')
    # the hall's land side: the shore here is 3 high (y66): cut a 6-wide trench (planks at y63) and 3 stairs up to the natural ground
    for x in range(-176, -166):
        for z in range(208, 214):
            sc.set(x, G, z, "dark_oak_planks" if (x + z) % 2 else PL); sc.fill(x, G + 1, z, x, G + 8, z, "air")
    for i in range(3):
        for z in range(208, 214): sc.set(-177 - i, G + 1 + i, z, stair("spruce", "W")); sc.fill(-177 - i, G, z, -177 - i, G + i, z, "dark_oak_planks"); sc.fill(-177 - i, G + 2 + i, z, -177 - i, G + 8, z, "air")
    for x in range(-176, -166, 4):
        for z in (207, 214): sc.fill(x, G + 3 if z == 207 else G + 4, z, x, G + 4, z, "spruce_fence"); sc.set(x, G + 5, z, 'lantern ["hanging"=false]')            # (the z=207 rim is one block lower: post down to the grass)
    # the wharf's far end: a lighthouse-style beacon and the berth boundary
    sc.fill(-147, G + 1, 306, -147, G + 10, 306, "white_concrete"); sc.set(-147, G + 11, 306, "sea_lantern")

def channel(sc, paths):
    cells = {}
    for p in paths:
        c, n = R.dredge_cells(p, lim=50); cells.update(n)
    # berth rectangles (hull + 4) and the rotation squares are covered by the swept sets; add the berths explicitly
    for name, (cx, cz, o) in BERTHS.items():
        hx, hz = (48, 10) if o in (0, 2) else (10, 48)
        for x in range(cx - hx, cx + hx + 1):
            for z in range(cz - hz, cz + hz + 1):
                f = R.floor(x, z)
                if 50 < f < 63: cells[(x, z)] = f
    n_islet = 0
    for (x, z), f in cells.items():
        sc.fill(x, 48, z, x, min(f, 62), z, "water")
    for (a, b, c, d) in R.CLEAR_ISLETS:                                                    # natural sandbar islet: everything above y48 becomes water / air
        for x in range(a, c + 1):
            for z in range(b, d + 1):
                nat = S.seafloor(x, z)
                if nat is None or nat <= 50: continue
                sc.fill(x, 48, z, x, 62, z, "water")
                if nat >= 63: sc.fill(x, 63, z, x, nat + 6, z, "air"); n_islet += 1
    return len(cells), n_islet

def main(out):
    P = json.load(open("/var/tmp/ship_paths.json")) if os.path.exists("/var/tmp/ship_paths.json") else None
    paths = [[tuple(c) for c in P["H->L"]], [tuple(c) for c in P["L->S"]]]
    sc = S.Scene(-200, 200, 420, 400, 30, 75)
    nd, ni = channel(sc, paths); print("dredged columns:", nd, "| islet columns cleared:", ni)
    import random; rng = random.Random(4)
    ps = S.Scene(-182, 200, -140, 312, 30, 80, P=60)                                      # Harbor terminal pieces
    terminal(sc2 := ps, rng)
    gp1 = S.Scene(170, 370, 210, 390, 55, 75, P=60); gp2 = S.Scene(310, 380, 350, 405, 55, 75, P=60)
    gangway(gp1, 190, 382, "z", -1)                                                      # Port Liana (gap z=382, quay wall z=383)
    gangway(gp2, 330, 396, "z", -1)                                                      # Sandport (gap z=396, quay wall z=397)
    gangway(sc2, -144, 256, "x", 1)                                                      # Harbor (gap x=-144 between wharf x=-145 and hull x=-143), ship to the east
    cmds = []
    for name, scn in (("chan", sc), ("hterm", ps), ("gangl", gp1), ("gangs", gp2)):
        cmds += scn.save(out, name)
    # fix up the place_cmds file written by each save() (last one wins): rewrite
    open(os.path.join(out, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
    HL = route_ops(paths[0]) + [{"op": "move", "dir": "E", "n": 4}, {"op": "move", "dir": "S", "n": 4}]                    # lattice goal (186,368) -> berth (190,372)
    LS = [{"op": "move", "dir": "W", "n": 4}, {"op": "move", "dir": "N", "n": 4}] + route_ops(paths[1]) + [{"op": "move", "dir": "S", "n": 2}]
    for f in (os.path.join(out, "ship_route.json"), os.path.join(HERE, "ship_route.json")): json.dump({"berths": BERTHS, "H->L": HL, "L->S": LS}, open(f, "w"))
    print("ops H->L:", HL); print("ops L->S:", LS)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); main(out)
