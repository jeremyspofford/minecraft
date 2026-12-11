#!/usr/bin/env python3
"""Renovate the generic tower() buildings (ladder + bare floors) into real buildings.
usage: tower_reno.py <index 1-8 | all> [--towers towers.json] > commands.txt

Existing tower (verified): solid frame box x..x+w-1, z..z+d-1, y181..top (top = 181+4F); hollow inside; glass bands between frame columns;
floors = polished_andesite slabs at y=181+4k (k=1..F-1); roof slab at y=top; ONE ladder up the inside of the north wall; door in the SOUTH wall.
Ground floor stands on the island surface (y180) = feet y181.  Levels (feet): f0=181, fk=181+4k+1, roof f_F=top+1.   Rises: 5, then 4, 4, ...

New: smooth-quartz floors, a switchback stair core (2-wide flights, alternate columns, stair ASCENDS toward N/S) from the lobby to the roof,
holes + iron-bar railings, floor-line facade bands, furnished lobby / offices / cubicles / lounge, a roof terrace with a safety rail."""
import json, sys

DIR = {"E": 0, "W": 1, "S": 2, "N": 3}
def stair(mat, asc): return f'{mat}_stairs ["weirdo_direction"={DIR[asc]},"upside_down_bit"=false]'
LANTERN_H = 'lantern ["hanging"=true]'

class B:
    def __init__(self): self.c = []
    def fill(self, x1, y1, z1, x2, y2, z2, b, replace=None):
        self.c.append(f"fill {min(x1,x2)} {min(y1,y2)} {min(z1,z2)} {max(x1,x2)} {max(y1,y2)} {max(z1,z2)} {b}" + (f" replace {replace}" if replace else ""))
    def put(self, x, y, z, b): self.c.append(f"setblock {x} {y} {z} {b}")

def renovate(T, b):
    x, z, w, d, F = T["x"], T["z"], T["w"], T["d"], T["floors"]
    frame = T["frame"]
    y0 = 181; top = y0 + 4 * F
    ix0, ix1, iz0, iz1 = x + 1, x + w - 2, z + 1, z + d - 2
    xm = x + w // 2                                   # door centre (south wall)
    f = [y0] + [y0 + 4 * k + 1 for k in range(1, F + 1)]       # feet level of each floor; f[F] = roof terrace
    R = [f[k + 1] - f[k] for k in range(F)]                    # rises
    b.c.append(f"# ---- tower {T['idx']} at ({x},{z}) {w}x{d}, {F} floors ----")

    # 0. clear the ladder + invisible lights; real floors everywhere (ground included), closed roof
    b.fill(x + 5, y0, z + 1, x + 5, top, z + 1, "air", replace="ladder")
    b.fill(ix0, y0 + 3, iz0, ix1, top - 1, iz1, "air", replace="light_block_12")      # NB: the level is part of the block name
    b.fill(ix0, 180, iz0, ix1, 180, iz1, "smooth_quartz")                    # lobby floor (was the island's grass)
    for k in range(1, F):
        b.fill(ix0, y0 + 4 * k, iz0, ix1, y0 + 4 * k, iz1, "smooth_quartz")
    b.fill(ix0, top, iz0, ix1, top, iz1, frame)                              # roof slab (also closes the old ladder hole)

    # 1. facade: floor-line bands so the glass reads floor by floor
    for k in range(1, F):
        yy = y0 + 4 * k
        b.fill(x, yy, z, x + w - 1, yy, z, frame); b.fill(x, yy, z + d - 1, x + w - 1, yy, z + d - 1, frame)
        b.fill(x, yy, z, x, yy, z + d - 1, frame); b.fill(x + w - 1, yy, z, x + w - 1, yy, z + d - 1, frame)

    # 2. stair core.  flight k: level k -> k+1.  even k: columns P=(x+1,x+2) ascending N ; odd k: columns Q=(x+3,x+4) ascending S
    P, Q = (x + 1, x + 2), (x + 3, x + 4)
    first = iz1; flights = []
    for k in range(F):
        n, fk = R[k], f[k]
        if k % 2 == 0: cols, asc, rows = P, "N", [first - i for i in range(n)]; nxt = rows[-1] - 1
        else:          cols, asc, rows = Q, "S", [first + i for i in range(n)]; nxt = rows[-1] + 1
        flights.append(dict(k=k, n=n, fk=fk, cols=cols, asc=asc, rows=rows, access=nxt))
        first = nxt
    assert min(min(fl["rows"]) for fl in flights) >= iz0 and max(max(fl["rows"]) for fl in flights) <= iz1, "stair core does not fit"
    for fl in flights:                               # holes first (in the slab row above the flight), stairs + support after
        s = fl["fk"] + fl["n"] - 1                   # slab row above = top stair's y
        b.fill(fl["cols"][0], s, min(fl["rows"]), fl["cols"][1], s, max(fl["rows"]), "air")
    for fl in flights:
        for i, row in enumerate(fl["rows"]):
            y = fl["fk"] + i
            b.fill(fl["cols"][0], y, row, fl["cols"][1], y, row, stair("quartz", fl["asc"]))
            if i:
                b.fill(fl["cols"][0], fl["fk"], row, fl["cols"][1], y - 1, row, "smooth_quartz")
    # railings round every stairwell opening (not at the access end, not where another flight already blocks)
    solid = {}                                        # (x,z) cells that are solid at a given level because a flight occupies them
    for fl in flights:
        for row in fl["rows"]:
            for cx in fl["cols"]:
                solid.setdefault(fl["fk"], set()).add((cx, row))
    for fl in flights:
        lvl = f[fl["k"] + 1]
        hole = {(cx, r) for cx in fl["cols"] for r in fl["rows"]}
        access = {(cx, fl["access"]) for cx in fl["cols"]}
        nxt_solid = solid.get(lvl, set())
        rails = set()
        for (hx, hz) in hole:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (hx + dx, hz + dz)
                if n in hole or n in access or n in nxt_solid: continue
                if not (ix0 <= n[0] <= ix1 and iz0 <= n[1] <= iz1): continue
                rails.add(n)
        for (rx, rz) in sorted(rails):
            b.put(rx, lvl, rz, "iron_bars")

    # 3. furniture + lights.  Free area = the east block x+5..ix1 (the core owns x+1..x+4); the door passage stays clear on the ground floor.
    ex0, ex1 = x + 5, ix1
    def carpet(lvl, col, x1=ex0, x2=ex1, z1=iz0, z2=iz1): b.fill(x1, lvl, z1, x2, lvl, z2, col)
    for k in range(F):
        lvl = f[k]
        ceil_y = lvl + 3                              # hanging lanterns sit under the slab above (slab row = lvl+4... = s_{k+1})
        ceil_y = (f[k + 1] - 1) - 1
        for lx in range(ex0 + 1, ex1, 3):
            for lz in range(iz0 + 1, iz1, 4):
                if k == 0 and xm - 1 <= lx <= xm + 1 and lz >= iz1 - 3: pass
                b.put(lx, ceil_y, lz, LANTERN_H)
        kind = "lobby" if k == 0 else ("office", "cubicle", "lounge")[(k - 1) % 3]
        if kind == "lobby":
            b.fill(xm - 1, lvl, iz0 + 3, xm + 1, lvl, iz1, "red_carpet")
            b.fill(xm - 2, lvl, iz0 + 2, xm + 2, lvl, iz0 + 2, "spruce_planks")                  # reception desk
            b.put(xm - 2, lvl + 1, iz0 + 2, "lantern"); b.put(xm + 2, lvl + 1, iz0 + 2, "lantern")
            b.fill(xm - 2, lvl, iz0, xm + 2, lvl + 1, iz0, "bookshelf")
            for r in range(iz0 + 4, iz1 - 2, 2):
                b.put(ex1, lvl, r, stair("spruce", "E"))
                if r + 1 < iz1 - 2: b.put(ex1, lvl, r + 1, "azalea")
        elif kind == "office":
            carpet(lvl, "light_gray_carpet")
            for rz in range(iz0 + 1, iz1 - 2, 3):
                for dx in range(ex0 + 1, ex1, 3):
                    b.fill(dx, lvl, rz, dx + 1, lvl, rz, "spruce_planks"); b.put(dx, lvl + 1, rz, "black_concrete")
                    b.put(dx, lvl, rz + 1, stair("dark_oak", "S"))
        elif kind == "cubicle":
            carpet(lvl, "gray_carpet")
            for rz in range(iz0 + 2, iz1 - 2, 4):
                b.fill(ex0 + 1, lvl, rz, ex1, lvl + 1, rz, "light_gray_wool")                      # partition row (2 high)
                b.fill(ex0 + 1, lvl, rz + 1, ex1, lvl, rz + 1, "spruce_planks")                    # desk row
                for dx in range(ex0 + 1, ex1 + 1, 2):
                    b.put(dx, lvl + 1, rz + 1, "black_concrete")
                    b.put(dx, lvl, rz + 2, stair("birch", "S"))
        else:  # lounge
            carpet(lvl, "blue_carpet")
            cx, cz = (ex0 + ex1) // 2, (iz0 + iz1) // 2
            b.fill(cx - 1, lvl, cz - 1, cx + 1, lvl, cz + 1, "spruce_planks")
            b.put(cx, lvl + 1, cz, "lantern")
            for off in (-2, 2):
                b.fill(cx - 1, lvl, cz + off, cx + 1, lvl, cz + off, stair("quartz", "S" if off > 0 else "N"))   # seat faces the table, back away from it
            b.fill(ex1, lvl, iz0, ex1, lvl + 1, iz0 + 2, "bookshelf")
            b.put(ex0, lvl, iz0, "azalea"); b.put(ex1, lvl, iz1, "azalea")

    # 4. roof terrace: closed roof (hole only over the last flight), safety rail above the parapet, planters, benches, lanterns
    L = f[F]
    for (a1, c1, a2, c2) in ((x, z, x + w - 1, z), (x, z + d - 1, x + w - 1, z + d - 1), (x, z, x, z + d - 1), (x + w - 1, z, x + w - 1, z + d - 1)):
        b.fill(a1, L + 1, c1, a2, L + 1, c2, "iron_bars")
    for (px_, pz_) in ((ex0 + 1, iz0 + 1), (ex1 - 1, iz0 + 1), (ex0 + 1, iz1 - 1), (ex1 - 1, iz1 - 1)):
        b.put(px_, L, pz_, "spruce_planks"); b.put(px_, L + 1, pz_, "azalea")
    mid = (ex0 + ex1) // 2
    for r in (iz0 + 2, iz1 - 2):                      # benches: seat faces the middle of the terrace, back toward the nearest edge
        back = "N" if r < (iz0 + iz1) // 2 else "S"
        b.put(mid - 1, L, r, stair("spruce", back)); b.put(mid + 1, L, r, stair("spruce", back))
    for (qx, qz) in ((x, z), (x + w - 1, z), (x, z + d - 1), (x + w - 1, z + d - 1)):
        b.put(qx, L + 2, qz, "lantern")
    return flights, f

if __name__ == "__main__":
    args = sys.argv[1:]
    tj = "towers.json"
    if "--towers" in args: i = args.index("--towers"); tj = args[i + 1]; del args[i:i + 2]
    towers = json.load(open(tj))
    which = args[0] if args else "all"
    sel = towers if which == "all" else [t for t in towers if t["idx"] == int(which)]
    b = B()
    for T in sel: renovate(T, b)
    print("\n".join(b.c))
