#!/usr/bin/env python3
"""Pyramids with explorable interiors (used by desert_build.py).  A Pyr works in LOCAL coordinates (u = across, v = depth: the entrance face is v < 0, h = height above ground G) and maps them
to the world for any of four facings, so one description serves every pyramid.  ORDER RULE: carve rooms first, then corridors/ramps (they open the rooms' lining where they enter).
All interiors are verified with scene.Walk (probe points must be reachable from the ground in front of the entrance; secret doors count as open)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S
from bldg import stair, slab

SM, CUT, CH, BODY = "smooth_sandstone", "cut_sandstone", "chiseled_sandstone", "sandstone"
VEC = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}
def vec2dir(d): return {(1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[d]

class Pyr:
    def __init__(self, sc, cx, cz, b, G, facing, name):
        self.sc, self.cx, self.cz, self.b, self.G, self.f, self.name = sc, cx, cz, b, G, facing, name
        self.half = (b - 1) // 2
        self.chests = []; self.secrets = []; self.probes = []; self.doors = []
    def w(self, u, v):
        f = self.f
        if f == "N": a, c = u, v
        elif f == "E": a, c = -v, u
        elif f == "S": a, c = -u, -v
        else: a, c = v, -u
        return self.cx + a, self.cz + c
    def ld(self, d):
        du, dv = d; f = self.f
        if f == "N": a, c = du, dv
        elif f == "E": a, c = -dv, du
        elif f == "S": a, c = -du, -dv
        else: a, c = dv, -du
        return vec2dir((a, c))
    def set(self, u, v, h, b):
        x, z = self.w(u, v); self.sc.set(x, self.G + h, z, b)
    def fill(self, u1, v1, h1, u2, v2, h2, b):
        xa, za = self.w(u1, v1); xb, zb = self.w(u2, v2); self.sc.fill(xa, self.G + h1, za, xb, self.G + h2, zb, b)
    def shell(self, casing=SM, body=BODY, band=CH, cap="gold_block"):
        top = self.half
        for k in range(top + 1):
            hk = top - k; self.fill(-hk, -hk, k, hk, hk, k, body)
        for k in range(top + 1):
            hk = top - k
            for t in range(-hk, hk + 1):
                for (u, v, asc) in ((t, -hk, (0, 1)), (t, hk, (0, -1)), (-hk, t, (1, 0)), (hk, t, (-1, 0))):
                    self.set(u, v, k, band if (k % 8 == 7 and hk > 0) else (casing if (abs(t) == hk or k == top) else stair(casing, self.ld(asc))))
        self.set(0, 0, top, cap)
    def room(self, u1, v1, u2, v2, hf, hc, wall=CUT, floor=SM, ceil=SM):
        """air u1..u2 x v1..v2, floor block at hf, air hf+1..hc, 1-thick lining (ceiling block at hc+1).  Asserts the lining stays inside the pyramid above ground."""
        self.fill(u1 - 1, v1 - 1, hf, u2 + 1, v2 + 1, hc + 1, wall); self.fill(u1, v1, hf + 1, u2, v2, hc, "air")
        self.fill(u1, v1, hf, u2, v2, hf, floor); self.fill(u1 - 1, v1 - 1, hc + 1, u2 + 1, v2 + 1, hc + 1, ceil)
        if hc + 1 > 0:
            lim = self.half - (hc + 1)
            if max(abs(u1 - 1), abs(u2 + 1), abs(v1 - 1), abs(v2 + 1)) > lim: print(f"  !! {self.name}: room ({u1},{v1})-({u2},{v2}) top {hc + 1} breaches the pyramid (limit {lim})")
    def corridor(self, d, u0, v0, hf, length, width, hc=3, wall=CUT, floor=SM, ceil=SM):
        du, dv = d; r = width // 2
        for i in range(length):
            u, v = u0 + du * i, v0 + dv * i
            for t in range(-r - 1, r + 2):
                uu, vv = (u + t, v) if du == 0 else (u, v + t); edge = abs(t) == r + 1
                self.set(uu, vv, hf, floor if not edge else wall); self.set(uu, vv, hf + hc + 1, ceil)
                for h in range(hf + 1, hf + hc + 1): self.set(uu, vv, h, wall if edge else "air")
    def ramp(self, d, u0, v0, hf, n, width, up=True, hc=4, wall=CUT, ceil=SM, mat=SM):
        """n stair cells from (u0,v0) heading d.  up: stair i at h=hf+1+i (landing block hf+n); down: stair i at h=hf-i (landing block hf-n).  returns (u,v,h) of the landing"""
        du, dv = d; r = width // 2; asc = self.ld(d if up else (-du, -dv))
        for i in range(n):
            u, v = u0 + du * i, v0 + dv * i; hs = hf + 1 + i if up else hf - i
            for t in range(-r - 1, r + 2):
                uu, vv = (u + t, v) if du == 0 else (u, v + t); edge = abs(t) == r + 1
                for h in range(hs - 1, hs + hc + 1): self.set(uu, vv, h, wall if edge else "air")
                if not edge: self.set(uu, vv, hs, stair(mat, asc)); self.set(uu, vv, hs - 1, wall)
                self.set(uu, vv, hs + hc + 1, ceil)
        return u0 + du * n, v0 + dv * n, (hf + n if up else hf - n)
    def door_air(self, u, v, h1, h2, width=3):
        for t in range(-(width // 2), width // 2 + 1):
            for h in range(h1, h2 + 1): self.set(u + t, v, h, "air")
    def entrance_ramp(self, h_door, v_face, width=3):
        """outside stairs hugging the 45 degree face up to the door sill (block at h_door, first cell inside the face at v_face)"""
        r = width // 2
        for i in range(h_door):
            v = v_face - h_door + i; h = 1 + i
            for u in (-r - 1, r + 1): self.fill(u, v, h - 1, u, v, h + 1, CUT)
            for u in range(-r, r + 1): self.set(u, v, h, stair(SM, self.ld((0, 1)))); self.set(u, v, h - 1, CUT)
    def light(self, u, v, h): self.set(u, v, h, 'lantern ["hanging"=true]')
    def chest(self, u, v, h, face_local, table="chests/desert_pyramid"):
        name = {"N": "north", "S": "south", "E": "east", "W": "west"}[self.ld(face_local)]
        self.set(u, v, h, f'chest ["minecraft:cardinal_direction"="{name}"]'); x, z = self.w(u, v); self.chests.append((x, self.G + h, z, table))
    def secret(self, id, bu, bv, bh, face_local, door_box, closed=CUT, seconds=14):
        """stone button in the air cell (bu,bv,bh) facing `face_local` (away from its wall) that opens the wall cells door_box (local u1,v1,h1,u2,v2,h2) for a while"""
        fd = {"N": 2, "S": 3, "W": 4, "E": 5}[self.ld(face_local)]
        self.set(bu, bv, bh, f'stone_button ["facing_direction"={fd},"button_pressed_bit"=false]')
        x, z = self.w(bu, bv); u1, v1, h1, u2, v2, h2 = door_box; xa, za = self.w(u1, v1); xb, zb = self.w(u2, v2)
        box = [min(xa, xb), self.G + h1, min(za, zb), max(xa, xb), self.G + h2, max(za, zb)]
        self.secrets.append(dict(id=f"{self.name}_{id}", btn=[x, self.G + bh, z], box=box, closed=closed, seconds=seconds))
    def probe(self, label, u, v, h): self.probes.append((label, *self.w(u, v), self.G + h))
    def start(self, v_out):
        x, z = self.w(0, v_out); y = self.G + 6
        while y > self.G - 6 and self.sc.get(x, y, z) in ('void', 'minecraft:air'): y -= 1
        return (x, y + 1, z)

def check(sc, p, start):
    """BFS from the ground in front of the door; secret doors are treated as open"""
    boxes = [s["box"] for s in p.secrets]
    def get(x, y, z):
        for (a, b, c, d, e, f) in boxes:
            if a <= x <= d and b <= y <= e and c <= z <= f: return "minecraft:air"
        return sc.get(x, y, z)
    seen = S.Walk(get).reach(start, limit=900000)
    bad = [(l, x, y, z) for (l, x, z, y) in p.probes if (x, y, z) not in seen]
    print(f"  walk[{p.name}]: {len(seen)} cells reachable; probes {len(p.probes) - len(bad)}/{len(p.probes)}" + (f"   UNREACHED {bad}" if bad else ""))
    return not bad

# =================================================================================== the interiors
def great(sc, cx, cz, G):
    p = Pyr(sc, cx, cz, 63, G, "N", "great"); p.shell()
    p.entrance_ramp(8, -23)
    # rooms first
    p.room(-4, -16, 4, -9, 8, 13)                                            # entry hall
    p.room(-3, 0, 3, 7, 16, 22)                                              # king's chamber
    p.room(-8, 1, -6, 6, 16, 20)                                             # hidden vault (west of the king)
    p.room(-15, -15, -9, -9, 8, 13)                                          # queen's chamber
    p.room(8, -14, 10, -10, 8, 12)                                           # landing east of the hall
    p.room(6, 6, 14, 15, -7, -1)                                             # the pit (underground)
    # connections
    p.corridor((0, 1), 0, -23, 8, 7, 3, hc=3); p.door_air(0, -23, 9, 11)     # door passage v-23..-17
    p.ramp((0, 1), 0, -8, 8, 8, 5, up=True, hc=5)                            # Grand Gallery -> king (landing h16 at v0)
    p.corridor((-1, 0), -5, -12, 8, 4, 3, hc=3)                              # to the queen
    p.corridor((1, 0), 5, -12, 8, 4, 3, hc=3)                                # east to the landing
    p.ramp((0, 1), 9, -9, 8, 15, 3, up=False, hc=4)                          # down to the pit (landing h-7 at v6)
    for u in (-3, 3):
        for v in (-14, -11): p.fill(u, v, 9, u, v, 13, CH)
    for u in (-3, 0, 3): p.light(u, -15, 13); p.light(u, -10, 13)
    p.fill(-1, 4, 17, 1, 6, 17, "polished_blackstone"); p.fill(-1, 4, 18, 1, 6, 18, slab("polished_blackstone")); p.set(0, 7, 20, "gold_block")
    for (u, v) in ((-3, 1), (3, 1), (-3, 7), (3, 7)): p.fill(u, v, 17, u, v, 21, CH)
    for (u, v) in ((-2, 1), (2, 1), (-2, 6), (2, 6)): p.light(u, v, 22)
    for v in (1, 6): p.chest(-7, v, 17, (1, 0))
    p.fill(-8, 3, 17, -7, 4, 17, "gold_block"); p.light(-7, 3, 20); p.light(-7, 5, 20)
    p.secret("vault", -3, 4, 18, (1, 0), (-5, 3, 17, -4, 3, 18))
    p.fill(-14, -14, 9, -14, -11, 9, CH); p.chest(-13, -14, 9, (0, 1)); p.light(-12, -12, 13); p.light(-14, -10, 13)
    for (u, v) in ((7, 8), (13, 8), (7, 13), (13, 13)): p.light(u, v, -1)
    p.fill(9, 9, -6, 11, 11, -6, "gold_block"); p.chest(10, 13, -6, (0, -1)); p.chest(13, 7, -6, (-1, 0))
    p.probe("hall", 0, -12, 9); p.probe("king", 0, 3, 17); p.probe("queen", -12, -12, 9); p.probe("pit", 7, 8, -6); p.probe("vault", -6, 2, 17)
    return p, p.start(-33)

def sun(sc, cx, cz, G):
    p = Pyr(sc, cx, cz, 45, G, "E", "sun"); p.shell()
    p.entrance_ramp(6, -16)
    p.room(-8, -9, 8, 6, 6, 11)                                              # hall of pillars (ceiling lining h12: half 10)
    p.room(-8, 13, -2, 16, 0, 3)                                             # landing room at ground level
    p.room(7, 10, 17, 20, -8, -2)                                            # burial vault
    p.room(9, 22, 15, 26, -8, -3)                                            # hidden treasury
    p.corridor((0, 1), 0, -16, 6, 7, 3, hc=3); p.door_air(0, -16, 7, 9)
    p.ramp((0, 1), -5, 7, 6, 6, 3, up=False, hc=4)                           # south from the hall to the landing room (landing h0 at v13)
    p.ramp((1, 0), -1, 15, 0, 8, 3, up=False, hc=4)                          # east and down to the vault (landing h-8 at u7)
    for (u, v) in ((-5, -7), (5, -7), (-5, 3), (5, 3)): p.fill(u, v, 7, u, v, 11, CH); p.set(u, v, 7, "gold_block")
    for (u, v) in ((-7, -9), (7, -9), (-7, 5), (7, 5), (0, -9), (0, 5)): p.light(u, v, 11)
    p.fill(-1, -3, 7, 1, -1, 7, "lapis_block"); p.set(0, -2, 8, "lantern")
    for (u, v) in ((-7, 14), (-3, 15)): p.light(u, v, 3)
    for (u, v) in ((9, 12), (13, 12), (9, 18), (13, 18)): p.fill(u, v, -7, u, v, -3, CH)
    p.fill(10, 14, -7, 12, 16, -7, "polished_blackstone"); p.fill(10, 14, -6, 12, 16, -6, slab("polished_blackstone"))
    for (u, v) in ((8, 11), (16, 11), (8, 19), (16, 19)): p.light(u, v, -2)
    p.chest(16, 15, -7, (-1, 0)); p.chest(8, 15, -7, (1, 0))
    p.fill(10, 23, -8, 14, 25, -8, "gold_block"); p.chest(12, 25, -7, (0, -1)); p.chest(10, 25, -7, (0, -1)); p.chest(14, 25, -7, (0, -1)); p.light(12, 23, -3)
    p.secret("treasury", 13, 20, -6, (0, -1), (10, 21, -7, 11, 21, -6))
    p.probe("hall", 0, -6, 7); p.probe("landing", -5, 15, 1); p.probe("vault", 12, 18, -7); p.probe("treasury", 12, 23, -7)
    return p, p.start(-24)

def moon(sc, cx, cz, G):
    p = Pyr(sc, cx, cz, 33, G, "W", "moon"); p.shell()
    p.entrance_ramp(5, -11)
    p.room(-4, -5, 4, 2, 5, 9)                                               # antechamber
    p.room(-5, 14, 5, 20, -6, -1)                                            # burial chamber (underground)
    p.corridor((0, 1), 0, -11, 5, 6, 3, hc=3); p.door_air(0, -11, 6, 8)
    p.ramp((0, 1), 0, 3, 5, 11, 3, up=False, hc=4)                           # down to h-6 at v14
    p.fill(-1, -2, 6, 1, 0, 6, "gold_block"); p.set(0, -1, 7, "lantern")
    for (u, v) in ((-3, -4), (3, -4), (-3, 1), (3, 1)): p.light(u, v, 9)
    p.fill(-1, 16, -5, 1, 18, -5, "polished_blackstone"); p.fill(-1, 16, -4, 1, 18, -4, slab("polished_blackstone"))
    for (u, v) in ((-4, 15), (4, 15), (-4, 19), (4, 19)): p.light(u, v, -1)
    p.chest(-4, 17, -5, (1, 0)); p.chest(4, 17, -5, (-1, 0)); p.fill(-3, 20, -5, 3, 20, -5, "gold_block")
    p.probe("ante", 3, 0, 6); p.probe("burial", 0, 15, -5)
    return p, p.start(-19)

def small(sc, cx, cz, G, facing):
    p = Pyr(sc, cx, cz, 17, G, facing, "sat%d_%d" % (cx, cz)); p.shell()
    p.entrance_ramp(3, -5)
    p.room(-1, -1, 1, 1, 3, 5)
    p.corridor((0, 1), 0, -5, 3, 4, 3, hc=3); p.door_air(0, -5, 4, 6)
    p.light(0, 0, 5); p.chest(0, 1, 4, (0, -1))
    p.probe("room", 0, 0, 4)
    return p, p.start(-8)

def step(sc, cx, cz, G):
    """5 tiers (inset 4, 6 high), a wedge ramp up the -v face to the temple platform, a ground-level hall entered from the rear (+v) and a crypt below it"""
    p = Pyr(sc, cx, cz, 41, G, "N", "step"); half = 20
    tiers = [(20, 0, 5), (16, 6, 11), (12, 12, 17), (8, 18, 23), (4, 24, 29)]
    for (hf, h0, h1) in tiers:
        p.fill(-hf, -hf, h0, hf, hf, h1, BODY)
        for h in range(h0, h1 + 1):
            for t in range(-hf, hf + 1):
                for (u, v) in ((t, -hf), (t, hf), (-hf, t), (hf, t)): p.set(u, v, h, CH if h == h0 + 2 else SM)
        p.fill(-hf, -hf, h1, hf, hf, h1, SM)
    # rooms
    p.room(-6, -6, 6, 6, 0, 8, wall=CUT)                                     # hall of ascent (ground level; tier1 half 16 at the ceiling)
    p.room(-8, -22, 8, -15, -8, -3)                                          # crypt (underground, north of the hall)
    # rear door at v=+20 (h1..3), corridor v 20..7
    p.corridor((0, -1), 0, 20, 0, 14, 3, hc=3); p.door_air(0, 20, 1, 3)
    p.ramp((0, -1), -4, -7, 0, 8, 3, up=False, hc=4)                         # down into the crypt: stairs v-7..-14, landing h-8 at v-15
    for (u, v) in ((-4, -4), (4, -4), (-4, 4), (4, 4)): p.fill(u, v, 1, u, v, 8, CH)
    for (u, v) in ((-5, 0), (5, 0), (0, 5), (0, -5)): p.light(u, v, 8)
    p.fill(-1, -1, 1, 1, 1, 1, "gold_block"); p.set(0, 0, 2, 'lantern ["hanging"=false]')
    for (u, v) in ((-7, -21), (7, -21), (-7, -17), (7, -17)): p.light(u, v, -3)
    p.fill(-1, -21, -7, 1, -18, -7, "polished_blackstone"); p.fill(-1, -21, -6, 1, -18, -6, slab("polished_blackstone"))
    p.chest(-7, -20, -7, (1, 0)); p.chest(7, -20, -7, (-1, 0)); p.fill(-6, -22, -8, 6, -22, -8, "gold_block")
    # wedge ramp from the ground at v=-33 up to the platform (h29) at v=-4 (1:1), 5 wide, parapets
    for i in range(30):
        v = -33 + i; h = i
        if h >= 1:
            for u in range(-2, 3): p.fill(u, v, 0, u, v, h - 1, BODY); p.set(u, v, h, stair(SM, p.ld((0, 1))))
            for u in (-3, 3): p.fill(u, v, 0, u, v, h + 1, CUT)
            for u in range(-2, 3): p.fill(u, v, h + 1, u, v, h + 6, "air")
    # temple on the platform: pillars, roof, altar
    for (u, v) in ((-3, -3), (3, -3), (-3, 3), (3, 3), (0, -3), (0, 3), (-3, 0), (3, 0)): p.fill(u, v, 30, u, v, 33, CH)
    p.fill(-4, -4, 34, 4, 4, 34, SM); p.fill(-3, -3, 35, 3, 3, 35, slab(SM)); p.set(0, 0, 36, "gold_block")
    p.fill(-1, -1, 30, 1, 1, 30, "lapis_block"); p.set(0, 0, 31, 'lantern ["hanging"=false]')
    p.probe("top", 0, -2, 30); p.probe("hall", 2, 2, 1); p.probe("crypt", 4, -20, -7)
    return p, p.start(-36)
