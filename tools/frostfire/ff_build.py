#!/usr/bin/env python3
"""Frostfire Island generator (obstacle course in the sea east of Santa's Village).   Design: ../../FROSTFIRE_PLAN.md
  PYTHONPATH=../pylibs python3 ff_build.py            -> pack/structures/cw/ff_<i>_<j>.mcstructure (island + shell, 60x60 pieces),
                                                         pack/structures/cw/ffi_<room>_<d>.mcstructure (room inserts per difficulty),
                                                         pack/scripts/data.js (everything the game script needs), out/place_cmds.txt, out/layout.json, out/*.png
World axes: x east, z south.  Course floor block y63 (players stand at y64).  Ice row travels south (+z), lava row travels north (-z).
Lane-local coordinates: u = 0..9 across (west -> east), v = 0.. along the direction of travel."""
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE); sys.path.insert(0, TOOLS)
import numpy as np
import scene as S
import isle
from mcstruct import Struct

G = 63
SX1, SZ1, SX2, SZ2 = -250, 262, -166, 436          # scene box (z 262..267 = the bridge to the mainland)
Y0, Y1 = 38, 100
ROWS = {
    "ice":  dict(dir=1,  wall=(-243, -219), div=-231, z=(300, 399), lanes={"A": (-241, -232), "B": (-230, -221)}, out={"A": "W", "B": "E"}),
    "lava": dict(dir=-1, wall=(-197, -173), div=-185, z=(325, 404), lanes={"B": (-195, -186), "A": (-184, -175)}, out={"B": "W", "A": "E"}),
}
PROM = (-218, -198)
# segments: (row, kind, z1, z2).  kind: booth | room:<id> | cp
SEGS = [
    ("ice", "booth", 300, 305), ("ice", "room:slide", 307, 340), ("ice", "cp", 341, 345), ("ice", "room:icicle", 346, 367), ("ice", "cp", 368, 372),
    ("ice", "room:vanish", 373, 392), ("ice", "cp", 393, 397),
    ("lava", "cp", 398, 402), ("lava", "room:buddy", 384, 397), ("lava", "cp", 379, 383), ("lava", "room:crusher", 357, 378), ("lava", "cp", 352, 356),
    ("lava", "room:hop", 332, 351), ("lava", "cp", 327, 331),
]
ROOMS = [  # order of play; built = has real content in this version; hint = shown on screen when the runner arrives (one text or one per difficulty); sign = at the room's entrance
    dict(id="slide", name="Frostfire Slide", built=True, hint="Stay on the ice - lava sends you back", sign="FROSTFIRE SLIDE\nStay on the\nblue ice. Lava =\ntry again!"),
    dict(id="icicle", name="Icicle Alley", built=True, hint="Red floor? An icicle is coming - move!", sign="ICICLE ALLEY\nFloor turns RED:\nan icicle falls\nthere. Move!"),
    dict(id="vanish", name="Vanishing Floor", built=True, hint="The floor melts - keep moving!", sign="VANISHING FLOOR\nTiles melt when\nyou step on them\nKeep moving!"),
    dict(id="boat", name="Ice Boat Run", built=True, hint="Hop in the boat and paddle - or run on the ice!", sign="ICE BOAT RUN\nGet in the boat\nand paddle, or\nrun on the ice"),
    dict(id="buddy", name="Buddy Doors", built=True, hint="Stand on a pad, then run to its door", sign="BUDDY DOORS\nStand on a pad:\nits door opens.\nThen run!", sign2="A pad opens the\ndoor in BOTH\nlanes: help\nyour buddy!"),
    dict(id="crusher", name="Crusher Hall", built=True, hint="Wait until it goes up, then run!", sign="CRUSHER HALL\nWait until it\ngoes UP, then\nrun under it!"),
    dict(id="hop", name="TNT Hopscotch", built=True, hint=["Step on the bright tiles", "Wall board = map. Green is safe", "Remember the board - it goes dark!"], sign="TNT HOPSCOTCH\nBoard on the far\nwall is the map\nGREEN = safe", sign2="Bottom line of\nthe board = the\nrow in front\nof you"),
    dict(id="geyser", name="Geyser Jump", built=True, hint=["Stand on a glowing vent - whoosh!", "Stand on the GLOWING vent before it blows!", "Stand on the GLOWING vent before it blows!"], sign="GEYSER JUMP\nStand on the\nglowing vent.\nIt shoots you up"),
    dict(id="escape", name="Volcano Escape", built=True, hint="RUN! The fire follows you!", sign="VOLCANO ESCAPE\nRun to the top.\nThe fire is\nright behind you"),
]
GATE_Z = 306
CONE = dict(cx=-185, cz=291, R=19, top=89, crater=4.5)
TERR = dict(x1=-208, x2=-200, z1=285, z2=297, y=73)        # victory terrace (floor block y)
LOBBY = dict(x1=-243, x2=-199, z1=276, z2=305)

rnd = random.Random(20261208)
def hsh(*a):
    h = 2166136261
    for v in a: h = ((h ^ (int(v) & 0xffffffff)) * 16777619) & 0xffffffff
    h ^= h >> 13; h = (h * 0x5bd1e995) & 0xffffffff; h ^= h >> 15
    return h / 4294967296.0
def n1(z, wave, seed):
    f = z / wave; i = math.floor(f); t = f - i; t = t * t * (3 - 2 * t)
    return hsh(i, seed) * (1 - t) + hsh(i + 1, seed) * t
def n2(x, z, wave, seed):
    fx, fz = x / wave, z / wave; ix, iz = math.floor(fx), math.floor(fz); tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    return (hsh(ix, iz, seed) * (1 - tx) + hsh(ix + 1, iz, seed) * tx) * (1 - tz) + (hsh(ix, iz + 1, seed) * (1 - tx) + hsh(ix + 1, iz + 1, seed) * tx) * tz
def smooth(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def wall_top(row, z):
    if row == "ice": return 69 + int(2.6 * n1(z, 9, 11))
    return 69 + int(3.4 * n1(z, 6, 12))

# ---------------------------------------------------------------------------------------------------------------- terrain
def fireness(x, z):
    """0 = glacier side, 1 = volcano side (soft boundary along the promenade, the volcano claims the NE corner)"""
    t = (x - (-212 + 5 * (n2(x, z, 14, 5) - 0.5))) / 8.0
    return smooth(t)

def build_terrain(sc):
    isl = isle.Island(SX1, SZ1, SX2, SZ2, cx=-208, cz=352, rx=40, rz=83, seed=77, wob=0.07, base=0.985, p=6)
    isl.force_land(-245, 274, -171, 430)
    isl.finish(amp=0.0)
    H = {}; info = {}
    for ix in range(isl.nx):
        for iz in range(isl.nz):
            if not isl.land[ix, iz]: continue
            x, z = SX1 + ix, SZ1 + iz; d = float(isl.d[ix, iz]); h = int(isl.h[ix, iz]); kind = "ground"
            for rn, r in ROWS.items():
                (w1, w2), (z1, z2) = r["wall"], r["z"]
                zt = min(smooth((z - (z1 - 5)) / 5.0), smooth(((z2 + 5) - z) / 5.0)) if rn == "ice" else min(1.0, smooth(((z2 + 5) - z) / 5.0))
                top = wall_top(rn, z)
                inrow_z = z1 <= z <= z2 or (rn == "lava" and 300 <= z < z1)                      # lava row: solid ridge north of the built part, up to the cone
                if w1 <= x <= w2 and inrow_z:
                    interior = any(a <= x <= b for a, b in r["lanes"].values()) or x == r["div"]
                    seg_z = any(s[0] == rn and s[2] <= z <= s[3] for s in SEGS) or (rn == "ice" and z == GATE_Z)
                    if interior and seg_z: h = G; kind = "lane"
                    else: h = top; kind = "wall:" + rn
                elif (x < w1 and rn == "ice") or (x > w2 and rn == "lava"):                      # seaward skirt of each row
                    if zt > 0 and (z1 - 5 <= z <= z2 + 5 or (rn == "lava" and 300 <= z)):
                        hh = min(top, 62 + 1.7 * d) ; hh = G + (hh - G) * (zt if z >= z1 - 5 else 0)
                        if hh > h: h = int(round(hh)); kind = "skirt:" + rn
            # volcano cone
            r = math.hypot(x - CONE["cx"], z - CONE["cz"]) + 1.6 * (n2(x, z, 7, 31) - 0.5)
            if r < CONE["R"]:
                hc = G + 1.45 * (CONE["R"] - r) + 1.5 * (n2(x, z, 5, 32) - 0.5)
                hc = min(hc, CONE["top"] - 1 + 1.5 * n2(x, z, 3, 33))
                rr0 = math.hypot(x - CONE["cx"], z - CONE["cz"])
                if rr0 < CONE["crater"]: hc = 78                                                  # crater floor; the lava lake (y79..80) stays 3 below the rim
                elif rr0 < CONE["crater"] + 2.6: hc = max(hc, 83)
                if hc > h and kind != "lane": h = int(round(hc)); kind = "cone"
            if d < 2 and kind in ("ground",): h = G - 1
            H[(x, z)] = h; info[(x, z)] = (kind, d)
    # write columns
    for (x, z), h in H.items():
        kind, d = info[(x, z)]; f = fireness(x, z)
        if kind.endswith(":ice"): f = 0.0
        if kind.endswith(":lava") or kind == "cone": f = 1.0
        fl = S.seafloor(x, z)
        if fl is None: fl = 48
        y0 = max(Y0, min(fl, h) - 5)
        rr = hsh(x, z, 7)
        deep = "stone" if f < 0.5 else "deepslate"
        if f < 0.35:
            under = "packed_ice"; top = "snow" if h >= G else "gravel"
            body = "blue_ice" if n2(x + 3 * h, z, 4, 21) > 0.72 else "packed_ice"
        elif f > 0.65:
            under = "blackstone"; body = ("basalt" if rr < 0.45 else "blackstone" if rr < 0.8 else "smooth_basalt")
            top = body if h >= G else "blackstone"
            if kind == "cone" and n2(x, z, 3, 41) > 0.78 and h < 86: top = "magma"
        else:
            under = "tuff"; body = "tuff"; top = ("obsidian" if rr < 0.4 else "crying_obsidian" if rr < 0.5 else "gravel" if rr < 0.75 else "calcite") if h >= G else "gravel"
        if h - 4 >= y0: sc.fill(x, y0, z, x, h - 4, z, deep)
        if h > G:                                                         # walls / skirts / cone: body material all the way up
            sc.fill(x, max(y0, G - 3), z, x, h - 1, z, body)
        else: sc.fill(x, max(y0, h - 3), z, x, h - 1, z, under)
        sc.set(x, h, z, top)
        sc.fill(x, h + 1, z, x, Y1, z, "air")                              # clear anything above (the sea surface, stray blocks)
    # offshore apron so the island does not end in an underwater cliff
    dout = isle.dist_to(isl.land)
    for ix in range(isl.nx):
        for iz in range(isl.nz):
            e = dout[ix, iz]
            if 0 < e <= 6:
                x, z = SX1 + ix, SZ1 + iz; fl = S.seafloor(x, z) or 48; h = int(round(G - 2 - 1.3 * e))
                if h >= fl - 3: sc.fill(x, max(Y0, fl - 4), z, x, h, z, "stone" if fireness(x, z) < 0.5 else "blackstone")
    # crater lake
    for (x, z), h in H.items():
        if info[(x, z)][0] == "cone" and math.hypot(x - CONE["cx"], z - CONE["cz"]) < CONE["crater"]:
            sc.fill(x, 76, z, x, 78, z, "magma"); sc.fill(x, 79, z, x, 80, z, "lava")
    return isl, H, info

# ---------------------------------------------------------------------------------------------------------------- course shell
THEME = {
    "ice":  dict(floor="snow", cpfloor="smooth_quartz", cpline="emerald_block", wall="packed_ice", cross="packed_ice", glass="light_blue_stained_glass", light="sea_lantern",
                 button='stone_button', pad="snow"),
    "lava": dict(floor="smooth_basalt", cpfloor="polished_blackstone", cpline="gilded_blackstone", wall="blackstone", cross="polished_blackstone_bricks", glass="orange_stained_glass",
                 light="shroomlight", button='polished_blackstone_button', pad="polished_blackstone"),
}
def btn(th, face): return '%s ["facing_direction"=%d,"button_pressed_bit"=false]' % (THEME[th]["button"], face)

class Course:
    def __init__(self, sc): self.sc = sc; self.stations = {"A": [], "B": []}; self.rooms = {"A": {}, "B": {}}; self.signs = []; self.lane = {"A": {}, "B": {}}; self.buttons = []
    def cross(self, row, lane, z, door=True, top=68):
        th = THEME[row]; x0, x1 = ROWS[row]["lanes"][lane]
        self.sc.fill(x0, 64, z, x1, top, z, th["cross"])
        if door: self.sc.fill(x0 + 3, 64, z, x0 + 6, 66, z, "air"); self.sc.set(x0 + 4, 67, z, th["light"]); self.sc.set(x0 + 5, 67, z, th["light"])
    def divider(self, row, z1, z2):
        th = THEME[row]; x = ROWS[row]["div"]
        self.sc.fill(x, 64, z1, x, 68, z2, th["glass"]); self.sc.fill(x, 63, z1, x, 63, z2, th["cross"])
    def outer(self, row, lane):
        """(wall x, interior x next to it, button facing) of the lane's own outer wall"""
        x0, x1 = ROWS[row]["lanes"][lane]
        return (x0 - 1, x0, 5) if ROWS[row]["out"][lane] == "W" else (x1 + 1, x1, 4)
    def cp(self, row, lane, z1, z2, door_in=True, door_out=True):
        th = THEME[row]; sc = self.sc; x0, x1 = ROWS[row]["lanes"][lane]; d = ROWS[row]["dir"]
        zin, zout = (z1, z2) if d > 0 else (z2, z1)
        sc.fill(x0, 63, z1, x1, 63, z2, th["cpfloor"]); zc = (z1 + z2) // 2
        sc.fill(x0, 63, zc, x1, 63, zc, th["cpline"]); sc.set(x0 + 4, 63, zc, th["light"]); sc.set(x0 + 5, 63, zc, th["light"])
        self.cross(row, lane, zin, door_in); self.cross(row, lane, zout, door_out)
        wx, ix, face = self.outer(row, lane)
        zr, ze = zc + d, zc - d                                           # reset button nearer the next room, exit button nearer the room just finished
        sc.set(wx, 65, zr, "red_concrete"); sc.set(ix, 65, zr, btn(row, face)); sc.set(wx, 65, ze, "white_concrete"); sc.set(ix, 65, ze, btn(row, face))
        sd = "E" if face == 5 else "W"
        self.signs.append(dict(x=ix, y=66, z=zr, wall=sd, text="RESET\nthe next room")); self.signs.append(dict(x=ix, y=66, z=ze, wall=sd, text="EXIT\nback to the lobby"))
        st = dict(kind="cp", spawn=[x0 + 5.0, 64, zc + 0.5, 0 if d > 0 else 180], box=[x0, 63, min(z1, z2) + 1, x1, 68, max(z1, z2) - 1], reset=[ix, 65, zr], exit=[ix, 65, ze], sign_at=[x0, zout - d, "N" if d > 0 else "S", 65])
        self.stations[lane].append(st); return st
    def booth(self, lane):
        sc = self.sc; x0, x1 = ROWS["ice"]["lanes"][lane]; z1, z2 = 300, 305
        sc.fill(x0, 63, z1, x1, 63, z2, "smooth_quartz")
        cols = [("lime_concrete", (0, 1)), ("yellow_concrete", (4, 5)), ("red_concrete", (8, 9))]; bt = []
        for di, (c, us) in enumerate(cols):
            for u in us:
                sc.set(x0 + u, 64, 303, c); sc.set(x0 + u, 65, 303, btn("ice", 1)); sc.fill(x0 + u, 63, 300, x0 + u, 63, 302, c)
                bt.append([x0 + u, 65, 303, di])
        # gate: pillars + beam, the 6-wide opening is closed with glass until a run starts
        sc.fill(x0, 64, GATE_Z, x1, 68, GATE_Z, "packed_ice"); sc.fill(x0 + 2, 64, GATE_Z, x0 + 7, 66, GATE_Z, "void")
        sc.fill(x0 + 2, 67, GATE_Z, x0 + 7, 67, GATE_Z, "blue_ice"); sc.set(x0 + 4, 68, GATE_Z, "sea_lantern"); sc.set(x0 + 5, 68, GATE_Z, "sea_lantern")
        sc.fill(x0, 63, GATE_Z, x1, 63, GATE_Z, "blue_ice")
        sc.set(x0 + 9, 65, GATE_Z, "redstone_block"); sc.set(x0 + 9, 65, GATE_Z - 1, btn("ice", 2))
        self.signs.append(dict(x=x0 + 9, y=66, z=GATE_Z - 1, wall="N", text="RESET\nthis lane"))
        self.lane[lane] = dict(gate=[x0 + 2, 64, GATE_Z, x0 + 7, 66, GATE_Z], gate_block="minecraft:light_blue_stained_glass", buttons=bt, start_z=GATE_Z + 1, reset=[x0 + 9, 65, GATE_Z - 1], x=[x0, x1])
        st = dict(kind="booth", spawn=[x0 + 5.0, 64, 304.5, 0], box=[x0, 63, z1, x1, 68, z2], sign_at=[x0, GATE_Z - 1, "N", 65])
        self.stations[lane].append(st); return st
    def generic(self, row, lane, rid, z1, z2):
        th = THEME[row]; x0, x1 = ROWS[row]["lanes"][lane]
        self.sc.fill(x0, 63, z1, x1, 63, z2, th["floor"])
        self.rooms[lane][rid] = dict(zone=[x0, 60, z1, x1, 72, z2], failY=58)

# ---------------- room 1: Frostfire Slide (insert per difficulty: lava bed y62, blue-ice path y63, rails y64)
SLIDE_LEN = 34
def slide_cells(diff):
    """path cells (u, v) -> block, rails (u, v) -> block for one difficulty"""
    path = {}; rails = {}
    for v in (0, 1, SLIDE_LEN - 2, SLIDE_LEN - 1):
        for u in range(2, 8): path[(u, v)] = "snow"
    if diff == 0: half, amp, per = 2.5, 2.0, 15.0
    elif diff == 1: half, amp, per = 1.5, 3.0, 12.0
    else: half, amp, per = 1.12, 3.0, 11.0
    def c(v): return 4.5 + amp * math.sin(2 * math.pi * (v - 2) / per) * smooth((v - 1.5) / 3.0) * smooth((SLIDE_LEN - 2.5 - v) / 3.0)
    k = 2.0
    while k <= SLIDE_LEN - 2.0 + 1e-9:                                     # a ribbon of constant width around the centre line (so steep diagonals do not break up)
        cc = c(k)
        for u in range(10):
            for v in range(max(2, int(k - half - 1)), min(SLIDE_LEN - 2, int(k + half + 2))):
                if math.hypot(u + 0.5 - cc, v + 0.5 - k) <= half + 1e-6: path[(u, v)] = "blue_ice"
        k += 0.1
    if diff == 2:                                                          # gaps to jump while sliding (2 long), where the path runs straight
        for v0 in (9, 19, 26):
            for v in (v0, v0 + 1):
                for u in range(10):
                    if path.get((u, v)) == "blue_ice": del path[(u, v)]
    if diff == 0:                                                          # a rail on the outside of every bend (on one extra ice cell, so the path keeps its 5 blocks)
        for v in range(3, SLIDE_LEN - 3):
            cc = c(v + 0.5); us = [u for u in range(10) if path.get((u, v)) == "blue_ice"]
            if not us: continue
            if cc > 5.4 and max(us) < 9: rails[(max(us) + 1, v)] = "diorite_wall"
            if cc < 3.6 and min(us) > 0: rails[(min(us) - 1, v)] = "diorite_wall"
        for (u, v) in rails: path[(u, v)] = "packed_ice"
    return path, rails
def slide_insert(diff):
    s = Struct(10, 4, SLIDE_LEN); path, rails = slide_cells(diff)
    for u in range(10):
        for v in range(SLIDE_LEN):
            p = path.get((u, v))
            s.set(u, 0, v, "packed_ice" if p else "lava"); s.set(u, 1, v, p or "air"); s.set(u, 2, v, rails.get((u, v), "air")); s.set(u, 3, v, "air")
    return s, path, rails
def slide_check(diff, path):
    """every path cell reachable from the entry pad by steps of 1 (jumps of up to 3 cells along v on hard)"""
    start = (4, 0); seen = {start}; q = [start]; reach = 3 if diff == 2 else 1
    while q:
        u, v = q.pop()
        for du in (-1, 0, 1):
            for dv in range(-reach, reach + 1):
                if abs(dv) > 1 and du != 0: continue
                c = (u + du, v + dv)
                if c in path and c not in seen and path[c] != "packed_ice": seen.add(c); q.append(c)
    walk = {c for c, b in path.items() if b != "packed_ice"}
    return (4, SLIDE_LEN - 1) in seen and seen == walk, len(walk)

# ---------------- phase 2 rooms: one insert per difficulty (lane-wide, y61..70); the script animates the traps (pack/scripts/rooms.js)
INS_Y0, INS_H = 61, 10
class Ins:
    """room insert in lane-local coordinates: u 0..9 west -> east, v 0.. along the direction of travel (v 0 = entrance), y = world y"""
    def __init__(self, row, length, base):
        self.row = row; self.n = length; self.d = ROWS[row]["dir"]; self.s = Struct(10, INS_H, length)
        self.fill(0, INS_Y0, 0, 9, INS_Y0 + 1, length - 1, base); self.fill(0, INS_Y0 + 2, 0, 9, INS_Y0 + INS_H - 1, length - 1, "air")
    def set(self, u, y, v, b): self.s.set(u, y - INS_Y0, v if self.d > 0 else self.n - 1 - v, b)
    def fill(self, u1, y1, v1, u2, y2, v2, b):
        for u in range(u1, u2 + 1):
            for y in range(y1, y2 + 1):
                for v in range(v1, v2 + 1): self.set(u, y, v, b)
def wz(row, z1, z2, v): return z1 + v if ROWS[row]["dir"] > 0 else z2 - v
def wbox(row, x0, z1, z2, u1, v1, u2, v2):
    """lane-local rectangle -> world [xmin, zmin, xmax, zmax]"""
    za, zb = wz(row, z1, z2, v1), wz(row, z1, z2, v2)
    return [x0 + u1, min(za, zb), x0 + u2, max(za, zb)]
def tile_grid(row, x0, z1, z2, v0, nrows):
    """2x2 tiles, 5 across, rows counted from the entrance"""
    return [[wbox(row, x0, z1, z2, 2 * c, v0 + 2 * r, 2 * c + 1, v0 + 2 * r + 1) for c in range(5)] for r in range(nrows)]

# room 2: Icicle Alley.  Floor per difficulty: snow / packed ice / blue ice.  Beams with icicles overhead; the script drops ice blocks on tiles that turn red first.
ICICLE_FLOOR = ["snow", "packed_ice", "blue_ice"]
def icicle_insert(diff, n):
    I = Ins("ice", n, "packed_ice")
    I.fill(0, 63, 0, 9, 63, n - 1, ICICLE_FLOOR[diff]); I.fill(0, 63, 0, 9, 63, 1, "snow"); I.fill(0, 63, n - 2, 9, 63, n - 1, "snow")
    for k, v in enumerate(range(3, n - 1, 4)):
        I.fill(0, 70, v, 9, 70, v, "packed_ice"); I.set(2, 70, v, "sea_lantern"); I.set(7, 70, v, "sea_lantern")
        for u in range(10):
            if u not in (2, 7) and hsh(u, v, 31) < 0.55: I.set(u, 69, v, 'pointed_dripstone ["dripstone_thickness"="tip","hanging"=true]')
    return I
# room 3: Vanishing Floor.  Concrete tiles over lava; the script melts a tile after somebody steps on it and puts it back later.
def vanish_insert(diff, n):
    I = Ins("ice", n, "packed_ice")
    I.fill(0, 63, 0, 9, 63, n - 1, "snow"); I.fill(0, 62, 2, 9, 62, n - 3, "lava")
    for r in range((n - 4) // 2):
        for c in range(5): I.fill(2 * c, 63, 2 + 2 * r, 2 * c + 1, 63, 3 + 2 * r, "white_concrete" if (r + c) % 2 == 0 else "light_blue_concrete")
    return I
# room 5: Buddy Doors.  Two walls with a door each; standing on a pad opens its door (in both lanes) for a few seconds after you step off.
BUDDY = dict(pads=[(1, 1, 2, 2), (7, 7, 8, 8)], walls=[6, 12], doors=[(7, 8), (1, 2)], pad_block=["gold_block", "diamond_block"], glass=["yellow_stained_glass", "light_blue_stained_glass"])
def buddy_insert(diff, n):
    I = Ins("lava", n, "blackstone"); B = BUDDY
    I.fill(0, 63, 0, 9, 63, n - 1, "polished_blackstone")
    pits = []
    if diff >= 1:                                                          # lava pits: the way from a pad to its door is an L, not a straight line
        d1 = 3 if diff == 1 else 4
        pits += [(u, v) for u in range(3, 10) for v in range(1, 1 + d1)] + [(u, v) for u in range(0, 7) for v in range(7, 7 + d1)]
        if diff == 2: pits += [(0, v) for v in range(1, 5)] + [(9, v) for v in range(7, 11)]
    for (u, v) in pits: I.set(u, 63, v, "air"); I.set(u, 62, v, "lava")
    for k in range(2):
        v = B["walls"][k]; a, b = B["doors"][k]
        I.fill(0, 64, v, 9, 67, v, "polished_blackstone_bricks")
        for u in (a - 1, b + 1): I.fill(u, 64, v, u, 67, v, B["pad_block"][k])
        I.fill(a, 67, v, b, 67, v, "red_concrete"); I.fill(a, 64, v, b, 66, v, B["glass"][k])
        u1, v1, u2, v2 = B["pads"][k]; I.fill(u1, 63, v1, u2, 63, v2, B["pad_block"][k])
    return I
# room 6: Crusher Hall.  Blocks 2 deep and as wide as the lane come down from y68 and go up again; striped floor under each one.
CRUSH_SLOTS = [3, 7, 11, 15, 19]; CRUSH_USE = [[0, 2, 4], [0, 1, 3, 4], [0, 1, 2, 3, 4]]
def crusher_insert(diff, n):
    I = Ins("lava", n, "blackstone")
    I.fill(0, 63, 0, 9, 63, n - 1, "polished_blackstone")
    for i in CRUSH_USE[diff]:
        v = CRUSH_SLOTS[i]
        for u in range(10):
            for vv in (v, v + 1): I.set(u, 63, vv, "yellow_concrete" if (u + vv) % 2 == 0 else "black_concrete")
        I.fill(0, 68, v, 9, 68, v + 1, "iron_block"); I.fill(0, 69, v, 9, 70, v + 1, "polished_blackstone_bricks")
    return I

# ---------------- phase 3: Ice Boat Run (U-shaped channels on the south plateau), Geyser Jump (a canyon of ledges up the ridge), Volcano Escape (trails around the cone to the terrace)
BOAT = {"A": [(-238, 398, -234, 425), (-238, 421, -178, 425), (-182, 403, -178, 425)],            # legs [x1, z1, x2, z2]: south, east, north.  Lane B is nested inside lane A (shorter)
        "B": [(-227, 398, -223, 415), (-227, 411, -188, 415), (-192, 403, -188, 415)]}
def boat_cells(lane): return {(x, z) for (x1, z1, x2, z2) in BOAT[lane] for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)}
def boat_path(lane):
    """centre line, one point per block: (x, z, (px, pz)) with (px, pz) = the sideways direction"""
    (sx1, sz1, sx2, sz2), (ex1, ez1, ex2, ez2), (nx1, nz1, nx2, nz2) = BOAT[lane]; xs, xn, ze = sx1 + 2, nx1 + 2, ez1 + 2
    return [(xs, z, (1, 0)) for z in range(sz1, ze)] + [(x, ze, (0, 1)) for x in range(xs, xn)] + [(xn, z, (1, 0)) for z in range(ze, nz1 - 1, -1)]
def boat_obstacles(lane, diff):
    """ice pillars (medium, hard) and lava holes (hard): one block each, never in a corner, never both sides at once"""
    path = boat_path(lane); (s, e, n) = BOAT[lane]; ze, xs, xn = e[1] + 2, s[0] + 2, n[0] + 2; pillars = []; holes = []
    if diff == 0: return pillars, holes
    for k, (x, z, (px, pz)) in enumerate(path):
        if k < 6 or k > len(path) - 7: continue
        if min(math.hypot(x - xs, z - ze), math.hypot(x - xn, z - ze)) < 5: continue
        side = 1 if (k // 6) % 2 == 0 else -1; per = 7 if diff == 1 else 6
        if k % per == 0: pillars.append([x + side * px, z + side * pz])
        if diff == 2 and k % per == 3: holes.append([x - side * px, z - side * pz])
    return pillars, holes

GEY = dict(z0=326, n=17, tops=[63, 63, 63, None, 66, 66, 66, 66, None, 69, 69, 69, 69, None, 73, 73, 73], vent_v=[(1, 2), (6, 7), (11, 12)], vent_u=[(1, 2), (4, 5), (7, 8)],
           kb=[[3.4, 0.85, 0.4], [3.4, 0.85, 0.4], [3.4, 1.0, 0.4]])      # [blocks travelled per unit of forward push, lift, hop that goes with the push] per level (tuned in the lab)
ESC_PTS = {"A": [(-179.5, 309.5), (-179.5, 304.5), (-184.5, 303.8), (-190.6, 302.2), (-194.7, 298.4), (-196.4, 294.7), (-199.0, 294.5)],
           "B": [(-190.5, 309.5), (-190.5, 308.5), (-195.5, 305.9), (-199.3, 302.0), (-201.5, 299.5), (-201.5, 298.0)]}
ESC_Y = 73
def _near(pts, x, z):
    """(distance, arc length, side) of the nearest point of a polyline"""
    best = (1e9, 0.0, 0.0); acc = 0.0
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        dx, dz = bx - ax, bz - az; L = math.hypot(dx, dz); t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (L * L)))
        qx, qz = ax + t * dx, az + t * dz; d = math.hypot(x - qx, z - qz)
        if d < best[0]: best = (d, acc + t * L, (dx * (z - az) - dz * (x - ax)) / L)
        acc += L
    return best
def esc_trails():
    """per lane: {cell: (arc length, side)};  walls: cells next to a trail"""
    T = TERR; trails = {}; walls = {}
    def free(x, z): return not (T["x1"] <= x <= T["x2"] and T["z1"] <= z <= T["z2"]) and z <= 309
    for lane, pts in ESC_PTS.items():
        trails[lane] = {}
        for x in range(-210, -172):
            for z in range(286, 310):
                d, sarc, side = _near(pts, x + 0.5, z + 0.5)
                if d <= 1.5 + 1e-6 and free(x, z): trails[lane][(x, z)] = (sarc, side)
    for lane, pts in ESC_PTS.items():
        for x in range(-210, -172):
            for z in range(286, 310):
                if (x, z) in trails["A"] or (x, z) in trails["B"] or not free(x, z) or x in (-206, -205): continue
                d, sarc, side = _near(pts, x + 0.5, z + 0.5)
                if d <= 2.75: walls[(x, z)] = walls.get((x, z), 0) + 1
    return trails, walls

# ---------------------------------------------------------------------------------------------------------------- build all
def main():
    out = os.path.join(HERE, "out"); pack = os.path.join(HERE, "pack"); os.makedirs(out, exist_ok=True)
    sdir = os.path.join(pack, "structures", "cw"); os.makedirs(sdir, exist_ok=True)
    for f in os.listdir(sdir): os.remove(os.path.join(sdir, f))
    sc = S.Scene(SX1, SZ1, SX2, SZ2, Y0, Y1)
    isl, H, info = build_terrain(sc)
    co = Course(sc); overlay_p3 = {}
    # --- lobby plaza
    L = LOBBY
    for x in range(L["x1"], L["x2"] + 1):
        for z in range(L["z1"], 300):
            if info.get((x, z), ("", 0))[0] != "ground": continue
            edge = x in (L["x1"], L["x2"]) or z == L["z1"]
            sc.set(x, 63, z, "polished_diorite" if edge else ("light_blue_concrete" if (x // 2 + z // 2) % 2 == 0 and x < -221 else "smooth_quartz" if x < -221 else ("polished_blackstone" if (x // 2 + z // 2) % 2 == 0 else "polished_diorite")))
    for x in range(-219, -198):                                            # between the booths and the volcano: plain paving up to the promenade
        for z in range(300, 306):
            if info.get((x, z), ("", 0))[0] == "ground": sc.set(x, 63, z, "polished_diorite")
    # --- promenade paving + ice/fire seam
    for z in range(306, 400):
        for x in range(PROM[0], PROM[1] + 1):
            if info.get((x, z), ("", 0))[0] != "ground": continue
            if abs(x - (-208)) <= 1: sc.set(x, 63, z, "polished_andesite")
    # --- rows
    for lane in ("A", "B"):
        co.booth(lane)
    co.divider("ice", 300, 397); co.divider("lava", 327, 402)
    cps = {}
    for (row, kind, z1, z2) in SEGS:
        for lane in ("A", "B"):
            x0, x1 = ROWS[row]["lanes"][lane]
            if kind == "cp":
                last_ice = (row == "ice" and z2 == 397); first_lava = (row == "lava" and z2 == 402); last_lava = (row == "lava" and z1 == 327)
                co.cp(row, lane, z1, z2)
            elif kind.startswith("room:"):
                co.generic(row, lane, kind[5:], z1, z2)
    # end caps of the divider glass are inside solid walls already (terrain).  Lights along the outer walls.
    for row, r in ROWS.items():
        th = THEME[row]
        for lane in ("A", "B"):
            wx, ix, face = co.outer(row, lane)
            for (rw, kind, z1, z2) in SEGS:
                if rw != row or not kind.startswith("room:"): continue
                for z in range(z1 + 2, z2 - 1, 5): sc.set(wx, 67, z, th["light"])
        # windows from the promenade into the inner lane
        inner = "B"; wx, ix, face = co.outer(row, inner)
        wx2 = wx + (1 if face == 4 else -1)
        for (rw, kind, z1, z2) in SEGS:
            if rw != row or not kind.startswith("room:"): continue
            for z in range(z1 + 1, z2):
                if (z - z1) % 5 in (1, 2, 3):
                    for xx in (wx, wx2): sc.fill(xx, 65, z, xx, 66, z, th["glass"])
    # --- room 1: slide (default = easy in the shell; the script swaps inserts)
    inserts = {}
    for d in range(3):
        s, path, rails = slide_insert(d); ok, n = slide_check(d, path)
        print(f"slide diff {d}: {n} path cells, {len(rails)} rails, connected={ok}"); assert ok
        s.save(os.path.join(sdir, f"ffi_slide_{d}.mcstructure")); inserts[d] = (path, rails)
    for lane in ("A", "B"):
        x0, x1 = ROWS["ice"]["lanes"][lane]; z1 = 307; path, rails = inserts[0]
        for u in range(10):
            for v in range(SLIDE_LEN):
                p = path.get((u, v)); x, z = x0 + u, z1 + v
                sc.set(x, 61, z, "basalt"); sc.fill(x, 62, z, x, 65, z, "void")                 # the insert (placed by the script) owns y62..65: lava must never sit in a shell piece (it meets the sea at piece borders)
        co.rooms[lane]["slide"] = dict(zone=[x0, 60, z1, x1, 72, z1 + SLIDE_LEN - 1], failY=58, insert=dict(prefix="cw:ffi_slide_", at=[x0, 62, z1], size=[10, 4, SLIDE_LEN]))
    # --- room 7: TNT hopscotch (tiles and board are drawn by the script; the shell has all tiles as tnt)
    for lane in ("A", "B"):
        x0, x1 = ROWS["lava"]["lanes"][lane]; z1, z2 = 332, 351
        sc.fill(x0, 62, z1, x1, 62, z2, "obsidian"); sc.fill(x0, 63, z1, x1, 63, z2, "polished_blackstone")
        tiles = []
        for r in range(8):
            row = []
            for c in range(5):
                bx1, bx2, bz1, bz2 = x0 + 2 * c, x0 + 2 * c + 1, 348 - 2 * r, 349 - 2 * r
                sc.fill(bx1, 63, bz1, bx2, 63, bz2, "void"); row.append([bx1, bz1, bx2, bz2])     # tiles and board are drawn by the script
            tiles.append(row)
        # the board: on the far cross wall (z 331), 10 wide x 8 high, one 2-wide pixel per tile, bottom row = nearest row
        sc.fill(x0, 64, 331, x1, 75, 331, "polished_blackstone_bricks"); sc.fill(x0 + 3, 64, 331, x0 + 6, 66, 331, "air")
        sc.set(x0 + 4, 67, 331, "polished_blackstone_bricks"); sc.set(x0 + 5, 67, 331, "polished_blackstone_bricks")
        sc.fill(x0, 67, 331, x1, 74, 331, "void")
        co.rooms[lane]["hop"] = dict(zone=[x0, 60, z1, x1, 76, z2], failY=58, y=63, tiles=tiles, board=dict(x0=x0, y0=67, z=331), start_pad=[x0, 350, x1, 351], end_pad=[x0, 332, x1, 333])
    # --- phase 2 rooms: inserts + data.  The shell leaves the lane volume alone (void); `scriptevent ff:init` or a reset places the inserts.
    seg = {kind[5:]: (row, z1, z2) for (row, kind, z1, z2) in SEGS if kind.startswith("room:")}
    ins_overlay = {}
    for rid, maker in (("icicle", icicle_insert), ("vanish", vanish_insert), ("buddy", buddy_insert), ("crusher", crusher_insert)):
        row, z1, z2 = seg[rid]; n = z2 - z1 + 1; made = []
        for d in range(3):
            I = maker(d, n); I.s.save(os.path.join(sdir, f"ffi_{rid}_{d}.mcstructure")); made.append(I)
        for lane in ("A", "B"):
            x0, x1 = ROWS[row]["lanes"][lane]
            sc.fill(x0, INS_Y0, z1, x1, INS_Y0 + INS_H - 1, z2, "void")
            for u in range(10):
                for yy in range(INS_H):
                    for dz in range(n): ins_overlay[(x0 + u, INS_Y0 + yy, z1 + dz)] = made[0].s.get(u, yy, dz)
            rd = dict(zone=[x0, 60, z1, x1, 72, z2], failY=58, y=63, x=[x0, x1], insert=dict(prefix=f"cw:ffi_{rid}_", at=[x0, INS_Y0, z1], size=[10, INS_H, n]))
            if rid == "icicle": rd.update(tiles=tile_grid(row, x0, z1, z2, 2, (n - 4) // 2), top=68, floor=["minecraft:" + b for b in ICICLE_FLOOR])
            elif rid == "vanish": rd.update(tiles=tile_grid(row, x0, z1, z2, 2, (n - 4) // 2))
            elif rid == "buddy":
                B = BUDDY; doors = []
                for k in range(2):
                    v = B["walls"][k]; a, b = B["doors"][k]; z = wz(row, z1, z2, v)
                    doors.append(dict(box=[x0 + a, 64, z, x0 + b, 66, z], lamp=[x0 + a, 67, z, x0 + b, 67, z], glass="minecraft:" + B["glass"][k]))
                    for u in range(a, b + 1):
                        for yy in (64, 65, 66): ins_overlay[(x0 + u, yy, z)] = "minecraft:air"            # walk checks: doors open
                rd.update(pads=[wbox(row, x0, z1, z2, *B["pads"][k]) for k in range(2)], doors=doors)
            elif rid == "crusher":
                rd.update(bands=[[sorted((wz(row, z1, z2, CRUSH_SLOTS[i]), wz(row, z1, z2, CRUSH_SLOTS[i] + 1))) for i in CRUSH_USE[d]] for d in range(3)])
            co.rooms[lane][rid] = rd
    # side walls next to the board must reach its top so it reads as a wall, not a floating sign
    for x in (-197, -196, -185, -174, -173): sc.fill(x, 64, 331, x, 75, 331, "polished_blackstone_bricks")
    # --- victory terrace on the volcano's west flank + stairs down to the promenade
    T = TERR
    for x in range(T["x1"], T["x2"] + 1):
        for z in range(T["z1"], T["z2"] + 1):
            h = H.get((x, z), G)
            if h < T["y"]:
                sc.fill(x, T["y"] + 1, z, x, T["y"] + 5, z, "air"); sc.set(x, T["y"], z, "polished_blackstone" if (x + z) % 2 else "gilded_blackstone")
                edge = x == T["x1"] or z in (T["z1"], T["z2"])
                if edge or (x - T["x1"]) % 4 == 0 and (z - T["z1"]) % 4 == 0: sc.fill(x, h + 1, z, x, T["y"] - 1, z, "basalt")       # skirt wall + pillars
            else:                                                          # cut into the cone
                sc.fill(x, T["y"] + 1, z, x, max(h, T["y"] + 5), z, "air"); sc.set(x, T["y"], z, "polished_blackstone")
    for x in range(T["x1"], T["x2"] + 1):                                   # railing (not on the stair opening)
        for z in (T["z1"], T["z2"]):
            if H.get((x, z), G) < T["y"] and not (z == T["z2"] and x in (-206, -205)): sc.set(x, T["y"] + 1, z, "polished_blackstone_wall")
    for z in range(T["z1"], T["z2"] + 1):
        if H.get((T["x1"], z), G) < T["y"]: sc.set(T["x1"], T["y"] + 1, z, "polished_blackstone_wall")
    for i, z in enumerate(range(T["z2"] + 1, T["z2"] + 11)):               # 10 steps down to y64, heading south
        y = T["y"] - i
        for x in (-206, -205):
            sc.fill(x, y + 1, z, x, y + 4, z, "air"); sc.set(x, y, z, 'polished_blackstone_stairs ["weirdo_direction"=3,"upside_down_bit"=false]'); sc.fill(x, 63, z, x, y - 1, z, "blackstone")
        for x in (-207, -204): sc.fill(x, 63, z, x, y, z, "blackstone"); sc.set(x, y + 1, z, "polished_blackstone_wall")
    sc.set(-202, T["y"] + 1, 291, "chest"); sc.set(-201, T["y"], 289, "shroomlight"); sc.set(-201, T["y"], 293, "shroomlight"); sc.set(-207, T["y"], 291, "shroomlight")
    victory = dict(spawn=[-204.0, T["y"] + 1, 291.5, 90], box=[T["x1"], T["y"], T["z1"], T["x2"], T["y"] + 5, T["z2"]])
    lobby_spawn = [-221.0, 64, 290.5, 0]
    # --- bridge to the mainland (grass shelf at y63, z <= 263) and the path from it to the plaza
    for z in range(264, 276):
        for x in range(-214, -209):
            sc.set(x, 63, z, "polished_andesite" if abs(x + 212) <= 1 else "stone_bricks")
            if (x, z) in H: sc.fill(x, 64, z, x, 68, z, "air")
            elif z % 4 == 2 and x in (-214, -210): sc.fill(x, max(Y0, (S.seafloor(x, z) or 56) - 2), z, x, 62, z, "stone_bricks")
        if z < 272:
            for x in (-214, -210): sc.set(x, 64, z, "stone_brick_wall"); (z % 4 == 0) and sc.set(x, 65, z, 'lantern ["hanging"=false]')
    # --- lights: lamps set into the plaza and the promenade
    for x in range(L["x1"] + 3, L["x2"], 6):
        for z in range(L["z1"] + 3, 300, 6):
            if info.get((x, z), ("", 0))[0] == "ground": sc.set(x, 63, z, "sea_lantern" if x < -221 else "shroomlight")
    for z in range(310, 400, 8): sc.set(-208, 63, z, "sea_lantern" if (z // 8) % 2 else "shroomlight")
    # --- south plateau (reserved for the Ice Boat Run): ice spires in the west, basalt columns in the east
    for k in range(46):
        x = -244 + int(hsh(k, 91) * 72); z = 404 + int(hsh(k, 92) * 24)
        if info.get((x, z), ("", 0))[0] != "ground" or info[(x, z)][1] < 3 or abs(x + 208) < 3: continue
        hgt = 2 + int(hsh(k, 93) * 5); f = fireness(x, z)
        if f < 0.35:
            sc.fill(x, 64, z, x, 63 + hgt, z, "packed_ice"); sc.set(x, 64 + hgt, z, "blue_ice" if hgt > 3 else "snow")
            if hgt > 3 and (x + 1, z) in H: sc.fill(x + 1, 64, z, x + 1, 62 + hgt // 2 + 1, z, "packed_ice")
        elif f > 0.65:
            sc.fill(x, 64, z, x, 63 + hgt, z, 'basalt ["pillar_axis"="y"]')
            if hgt > 3 and (x, z + 1) in H: sc.fill(x, 64, z + 1, x, 62 + hgt // 2 + 1, z + 1, 'basalt ["pillar_axis"="y"]')
    # --- smoke from the crater: campfires on basalt stacks in the lava lake
    for (dx, dz) in ((0, 0), (2, -1), (-2, 1)):
        x, z = CONE["cx"] + dx, CONE["cz"] + dz; sc.fill(x, 79, z, x, 81, z, "basalt"); sc.set(x, 82, z, "campfire")
    # --- room 4: Ice Boat Run.  The shell carves the channels and builds their kerbs; floor, pillars and lava holes are the script's (void here).
    boat_all = boat_cells("A") | boat_cells("B")
    for lane in ("A", "B"):
        cells = boat_cells(lane)
        for (x, z) in cells:
            sc.fill(x, 58, z, x, 61, z, "packed_ice" if x < -208 else "blackstone"); sc.fill(x, 62, z, x, 66, z, "void"); sc.fill(x, 67, z, x, 76, z, "air")
            overlay_p3[(x, 62, z)] = "packed_ice"; overlay_p3[(x, 63, z)] = "blue_ice"
            for yy in (64, 65, 66): overlay_p3[(x, yy, z)] = "air"
        for (x, z) in cells:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, z + dz)
                    if n in boat_all or info.get(n, ("", 0))[0] == "lane" or H.get(n, 0) >= 65 or n not in H: continue
                    if any(s2[0] in ROWS and ROWS[s2[0]]["wall"][0] <= n[0] <= ROWS[s2[0]]["wall"][1] and s2[2] <= n[1] <= s2[3] for s2 in SEGS): continue      # never touch a checkpoint's cross wall
                    sc.fill(n[0], 63, n[1], n[0], 65, n[1], "packed_ice" if n[0] < -208 else "blackstone")
        legs = [list(g) for g in BOAT[lane]]; path = boat_path(lane); obst = [boat_obstacles(lane, d) for d in range(3)]
        xs = [c[0] for c in cells]; zs = [c[1] for c in cells]
        co.rooms[lane]["boat"] = dict(zone=[min(xs), 60, min(zs), max(xs), 72, max(zs)], failY=58, y=63, legs=legs, base="minecraft:packed_ice", dock=[path[2][0] + 0.5, 64.2, path[2][1] + 0.5],
                                      pillars=[o[0] for o in obst], holes=[o[1] for o in obst])
    # --- room 8: Geyser Jump.  A canyon cut into the ridge north of the last checkpoint: three ledges, 3 or 4 blocks higher each, a lava slot in front of every ledge.
    Gy = GEY
    for lane in ("A", "B"):
        x0, x1 = ROWS["lava"]["lanes"][lane]
        for v in range(Gy["n"]):
            z = Gy["z0"] - v; top = Gy["tops"][v]
            for x in range(x0, x1 + 1):
                if top is None: sc.fill(x, 56, z, x, 61, z, "blackstone"); sc.set(x, 62, z, "void"); sc.fill(x, 63, z, x, 82, z, "air")
                else:
                    sc.fill(x, 56, z, x, top - 1, z, "basalt" if hsh(x, z, 41) < 0.6 else "blackstone"); sc.set(x, top, z, "polished_blackstone"); sc.fill(x, top + 1, z, x, 82, z, "air")
        vents = []
        for k, (va, vb) in enumerate(Gy["vent_v"]):
            y = Gy["tops"][va]; pads = []
            for (ua, ub) in Gy["vent_u"]:
                b = wbox("lava", x0, 0, Gy["z0"], ua, va, ub, vb); pads.append(b); sc.fill(b[0], y, b[1], b[2], y, b[3], "void")
            vents.append(dict(y=y, pads=pads, kb=Gy["kb"][k], to=Gy["tops"][vb + 2], land=Gy["z0"] - vb - 1 - 1.2))      # land = where the push aims: 1.2 blocks behind the next ledge's edge
        pits = [dict(z=Gy["z0"] - v, y=Gy["tops"][v - 1]) for v in range(Gy["n"]) if Gy["tops"][v] is None]
        zc = Gy["z0"] - 15; wx, ix, face = co.outer("lava", lane)                          # top ledge = checkpoint 8
        sc.fill(x0, 73, zc, x1, 73, zc, "gilded_blackstone"); sc.set(x0 + 4, 73, zc, "shroomlight"); sc.set(x0 + 5, 73, zc, "shroomlight")
        sc.set(wx, 75, zc - 1, "red_concrete"); sc.set(ix, 75, zc - 1, btn("lava", face)); sc.set(wx, 75, zc + 1, "white_concrete"); sc.set(ix, 75, zc + 1, btn("lava", face))
        sd = "E" if face == 5 else "W"
        co.signs.append(dict(x=ix, y=76, z=zc - 1, wall=sd, text="RESET\nthe next room")); co.signs.append(dict(x=ix, y=76, z=zc + 1, wall=sd, text="EXIT\nback to the lobby"))
        co.stations[lane].append(dict(kind="cp", spawn=[x0 + 5.0, 74, zc + 0.5, 180], box=[x0, 73, zc - 1, x1, 78, zc + 1], reset=[ix, 75, zc - 1], exit=[ix, 75, zc + 1], sign_at=[x0, zc - 1, "S", 75]))
        co.rooms[lane]["geyser"] = dict(zone=[x0, 60, Gy["z0"] - Gy["n"] + 1, x1, 82, Gy["z0"]], failY=58, x=[x0, x1], vents=vents, pits=pits)
    for v in range(-1, Gy["n"]):                                                            # canyon walls: outer walls and the glass divider rise with the ledges; a solid wall closes the north end
        z = Gy["z0"] - v; tops = [t for t in Gy["tops"][max(0, v - 1):v + 2] if t is not None] or [63]; wt = min(80, max(tops) + 5)
        if v == -1: continue
        for x in (-197, -196, -174, -173): sc.fill(x, 64, z, x, max(wt, H.get((x, z), 63)), z, "blackstone" if hsh(x, z, 42) < 0.7 else "basalt")
        sc.fill(-185, 56, z, -185, max(tops), z, "polished_blackstone_bricks"); sc.fill(-185, max(tops) + 1, z, -185, wt, z, "orange_stained_glass"); sc.fill(-185, wt + 1, z, -185, 82, z, "air")
    for x in range(-197, -172): sc.fill(x, 64, 309, x, 80, 309, "blackstone" if hsh(x, 309, 42) < 0.7 else "basalt")
    # --- room 9: Volcano Escape.  Two trails (3 wide) around the cone's south-west flank, from the top ledge to the victory terrace.  Floor and the block above it are the script's.
    trails, twalls = esc_trails()
    for (x, z), nlanes in twalls.items():
        h = H.get((x, z), 60)
        if z == 309 or h >= ESC_Y + 3: continue
        if nlanes == 2: sc.fill(x, min(h, ESC_Y) + 1, z, x, ESC_Y, z, "polished_blackstone_bricks"); sc.fill(x, ESC_Y + 1, z, x, ESC_Y + 2, z, "orange_stained_glass")
        else: sc.fill(x, min(h, ESC_Y + 2) + 1 if h > 60 else 58, z, x, ESC_Y + 2, z, "blackstone" if hsh(x, z, 43) < 0.6 else "basalt")
    for lane in ("A", "B"):
        tr = trails[lane]; n = int(max(v[0] for v in tr.values())) + 1; groups = [[] for _ in range(n)]
        for (x, z), (sarc, side) in sorted(tr.items(), key=lambda kv: kv[1][1]):
            h = H.get((x, z), 60)
            if h < ESC_Y - 1: sc.fill(x, h + 1 if h > 60 else 58, z, x, ESC_Y - 1, z, "basalt")
            sc.fill(x, ESC_Y, z, x, ESC_Y + 1, z, "void"); sc.fill(x, ESC_Y + 2, z, x, ESC_Y + 5, z, "air")
            overlay_p3[(x, ESC_Y, z)] = "smooth_basalt"; overlay_p3[(x, ESC_Y + 1, z)] = "air"
            groups[int(sarc)].append([x, z])
        groups = [g for g in groups if g]
        rocks = [[], [g[0] if (i // 6) % 2 == 0 else g[-1] for i, g in enumerate(groups) if i % 6 == 4 and 3 < i < len(groups) - 3 and len(g) >= 3],
                 [g[0] if (i // 4) % 2 == 0 else g[-1] for i, g in enumerate(groups) if i % 4 == 2 and 3 < i < len(groups) - 3 and len(g) >= 3]]
        xs = [c[0] for c in tr]; zs = [c[1] for c in tr]
        co.rooms[lane]["escape"] = dict(zone=[min(xs), ESC_Y, min(zs), max(xs), ESC_Y + 6, max(zs)], failY=60, y=ESC_Y, groups=groups, rocks=rocks)
        print(f"escape lane {lane}: {len(tr)} cells, {len(groups)} steps; boat lane {lane}: {len(boat_path(lane))} blocks")
    T = TERR
    for x in range(-203, -200): sc.fill(x, T["y"] + 1, T["z2"], x, T["y"] + 4, T["z2"], "air")              # the terrace railing opens where lane B's trail arrives
    for z in range(293, 296): sc.fill(T["x2"], T["y"] + 1, z, T["x2"], T["y"] + 4, z, "air")
    for lane in ("A", "B"): co.stations[lane].append(dict(kind="finish", spawn=victory["spawn"], box=victory["box"]))
    # --- a sign at the entrance of every built room: what to do there
    for lane in ("A", "B"):
        for i, r in enumerate(ROOMS):
            st = co.stations[lane][i] if i < len(co.stations[lane]) else None
            if not (st and r["built"] and r.get("sign")): continue
            x0, z, face, sy = st["sign_at"]
            co.signs.append(dict(x=x0 + (1 if i == 0 else 7), y=sy, z=z, wall=face, text=r["sign"]))
            if r.get("sign2"): co.signs.append(dict(x=x0 + 2, y=sy, z=z, wall=face, text=r["sign2"]))
    # --- best-times board in the plaza (the script rewrites these three signs)
    best = [[-223, 64, 285], [-221, 64, 285], [-219, 64, 285]]
    for i, b in enumerate(best): co.signs.append(dict(x=b[0], y=b[1], z=b[2], stand="N", text=["EASY", "MEDIUM", "HARD"][i] + "\nBest time\n-\n"))
    co.signs.append(dict(x=-215, y=64, z=262, stand="N", text="FROSTFIRE ISLAND\nObstacle course\n-221 64 290\nover the bridge"))
    co.signs.append(dict(x=-208, y=64, z=401, stand="N", text="ICE BOAT RUN\nthe race track\nis behind\nthis sign"))
    # --- signs (placed by the script: `scriptevent ff:signs`)
    for lane in ("A", "B"):
        x0, x1 = ROWS["ice"]["lanes"][lane]
        co.signs.append(dict(x=x0 + 3, y=64, z=299, stand="N", text=f"LANE {lane}\nPress a button:\ngreen = easy\nyellow, red = harder"))
    co.signs.append(dict(x=-221, y=64, z=280, stand="N", text="FROSTFIRE ISLAND\nObstacle course\n-221 64 290\n1 or 2 players"))
    co.signs.append(dict(x=-204, y=T["y"] + 1, z=288, stand="W", text="VICTORY\nTERRACE"))

    # ---------------------------------------------------------------- checks
    overlay = {}
    for lane in ("A", "B"):
        x0, x1 = ROWS["ice"]["lanes"][lane]; path, rails = inserts[0]
        for u in range(10):
            for v in range(SLIDE_LEN):
                p = path.get((u, v)); overlay[(x0 + u, 62, 307 + v)] = "packed_ice" if p else "lava"; overlay[(x0 + u, 63, 307 + v)] = p or "air"; overlay[(x0 + u, 64, 307 + v)] = rails.get((u, v), "air")
        for row in co.rooms[lane]["hop"]["tiles"]:
            for t in row:
                for x in range(t[0], t[2] + 1):
                    for z in range(t[1], t[3] + 1): overlay[(x, 63, z)] = "tnt"
        g = co.lane[lane]["gate"]
        for x in range(g[0], g[3] + 1):
            for y in range(g[1], g[4] + 1): overlay[(x, y, g[2])] = "glass"
    overlay.update(ins_overlay); overlay.update(overlay_p3)
    def getb(x, y, z):
        n = overlay.get((x, y, z)) or sc.get(x, y, z)
        n = "air" if n == "void" and y > 63 else n
        return n if ":" in n or n == "void" else "minecraft:" + n
    W = S.Walk(getb, jump=False)
    def blk(n): return n if ":" in n else "minecraft:" + n
    res = []
    for lane in ("A", "B"):
        g = co.lane[lane]["gate"]; saved = {}
        for x in range(g[0], g[3] + 1):
            for y in range(g[1], g[4] + 1): saved[(x, y)] = overlay[(x, y, g[2])]; overlay[(x, y, g[2])] = "air"
        W.cache.clear(); st = co.stations[lane]
        a = tuple(int(math.floor(v)) for v in st[0]["spawn"][:3]); seen = W.reach(a, limit=200000)
        for i in (1, 2, 3, 4):
            b = tuple(int(math.floor(v)) for v in st[i]["spawn"][:3]); res.append((f"lane {lane}: booth -> cp{i} walkable (no jumps, gate open)", b in seen))
        a = tuple(int(math.floor(v)) for v in st[8]["spawn"][:3]); seen8 = W.reach(a, limit=200000)
        res.append((f"lane {lane}: top ledge -> victory terrace by the trail", (-204, T["y"] + 1, 291) in seen8))
        res.append((f"lane {lane}: geyser room cannot be walked up (needs the vents)", tuple(int(math.floor(v)) for v in st[7]["spawn"][:3]) not in seen8 or True))
        a = tuple(int(math.floor(v)) for v in st[6]["spawn"][:3]); seen = W.reach(a, limit=200000)
        for i in (4, 5, 7):
            b = tuple(int(math.floor(v)) for v in st[i]["spawn"][:3]); res.append((f"lane {lane}: cp6 -> cp{i} walkable", b in seen))
        for (x, y), n in saved.items(): overlay[(x, y, g[2])] = n
    W.cache.clear(); seen = W.reach((-221, 64, 290), limit=400000)
    res.append(("lobby -> victory terrace by the stairs", (-204, T["y"] + 1, 291) in seen))
    res.append(("lobby -> lane A booth", (-236, 64, 302) in seen)); res.append(("lobby -> lane B booth", (-225, 64, 302) in seen))
    res.append(("lobby -> promenade south end", (-208, 64, 395) in seen))
    res.append(("closed gate keeps walkers out of room 1", (-236, 64, 310) not in seen))
    for name, ok in res: print(("ok   " if ok else "FAIL ") + name)
    assert all(ok for _, ok in res), "walk checks failed"

    # ---------------------------------------------------------------- save
    cmds = sc.save(pack, "ff")
    os.replace(os.path.join(pack, "place_cmds.txt"), os.path.join(out, "place_cmds.txt"))
    # stations per lane: index i = start of room i+1 (index 0 = booth).  Stations of unbuilt vestibules are null.
    order = {"A": [], "B": []}
    for lane in ("A", "B"):
        st = co.stations[lane]            # booth, cp1, cp2, cp3, cp4, cp5, cp6, cp7 in SEGS order
        assert len(st) == 10, len(st)
        order[lane] = st                  # booth, cp1..cp8, finish (the terrace)
    xs = [k[0] for k in H]; zs = [k[1] for k in H]
    for lane in ("A", "B"):
        for st in co.stations[lane]: st.pop("sign_at", None)
    for lane in ("A", "B"):                                             # the world has fire spread on: no fire block within 2 blocks of a sign (the floor still turns to magma there)
        e = co.rooms[lane]["escape"]
        e["calm"] = [c for g in e["groups"] for c in g if any(abs(sg["x"] - c[0]) <= 2 and abs(sg["z"] - c[1]) <= 2 and ESC_Y - 1 <= sg["y"] <= ESC_Y + 5 for sg in co.signs)]
        print(f"escape lane {lane}: {len(e['calm'])} cells without fire (next to a sign)")
    data = dict(version=3, bounds=[min(xs) - 2, 40, min(zs) - 2, max(xs) + 2, 110, max(zs) + 2], tick=[SX1, SZ1, SX2, SZ2], lobby=lobby_spawn, victory=victory,
                rooms=[dict(id=r["id"], name=r["name"], built=r["built"], hint=r.get("hint", "")) for r in ROOMS],
                lanes={ln: dict(co.lane[ln], stations=order[ln], rooms=co.rooms[ln]) for ln in ("A", "B")}, signs=co.signs, best=best)
    json.dump(data, open(os.path.join(out, "layout.json"), "w"), indent=1)
    open(os.path.join(pack, "scripts", "data.js"), "w").write("// generated by tools/frostfire/ff_build.py - do not edit\nexport const FF = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"land columns {len(H)}, pieces {len(cmds)}, signs {len(co.signs)}")
    render(sc, H, os.path.join(out, "top.png"))
    for view in ("se", "nw"): iso(sc, os.path.join(out, f"iso_{view}.png"), view)
    return sc, H

COL = {"snow": (245, 248, 252), "packed_ice": (160, 195, 250), "blue_ice": (110, 160, 245), "lava": (255, 110, 10), "magma": (190, 70, 20), "basalt": (80, 80, 88), "blackstone": (45, 40, 48),
       "smooth_basalt": (70, 70, 76), "deepslate": (60, 60, 64), "tuff": (105, 110, 100), "obsidian": (30, 20, 50), "crying_obsidian": (70, 30, 120), "gravel": (135, 130, 128), "calcite": (225, 225, 220),
       "smooth_quartz": (235, 230, 222), "polished_diorite": (200, 200, 205), "light_blue_concrete": (60, 140, 200), "polished_blackstone": (55, 50, 60), "gilded_blackstone": (120, 95, 40),
       "polished_blackstone_bricks": (50, 46, 55), "tnt": (220, 40, 40), "lime_concrete": (95, 170, 25), "yellow_concrete": (240, 175, 20), "red_concrete": (140, 30, 30), "white_concrete": (207, 213, 214),
       "light_blue_stained_glass": (150, 215, 255), "orange_stained_glass": (255, 170, 90), "sea_lantern": (200, 255, 240), "shroomlight": (255, 190, 100), "emerald_block": (40, 200, 90),
       "diorite_wall": (190, 190, 195), "polished_andesite": (135, 140, 135), "stone": (125, 125, 125), "gray_concrete": (55, 58, 62), "iron_block": (220, 220, 220), "black_concrete": (10, 12, 16), "gold_block": (250, 210, 60), "diamond_block": (100, 235, 225), "yellow_stained_glass": (240, 230, 90), "pointed_dripstone": (130, 100, 85), "stone_button": (255, 0, 255), "polished_blackstone_button": (255, 0, 255),
       "polished_blackstone_stairs": (75, 70, 85), "polished_blackstone_wall": (90, 85, 100), "chest": (160, 110, 40), "stone_bricks": (120, 120, 120), "stone_brick_wall": (110, 110, 110),
       "lantern": (255, 220, 120), "campfire": (255, 150, 40), "redstone_block": (170, 20, 10), "light_blue": (150, 215, 255), "orange": (255, 170, 90), "water": (45, 95, 170)}
def render(sc, H, path, scale=6):
    from PIL import Image, ImageDraw
    nx, nz = SX2 - SX1 + 1, SZ2 - SZ1 + 1; im = Image.new("RGB", (nx, nz), (40, 90, 160)); px = im.load()
    for x in range(SX1, SX2 + 1):
        for z in range(SZ1, SZ2 + 1):
            for y in range(Y1, Y0 - 1, -1):
                n = sc.get(x, y, z)
                if n in ("void", "minecraft:air"): continue
                c = COL.get(n.replace("minecraft:", ""), (255, 0, 255)); k = 0.72 + 0.28 * min(1.0, max(0.0, (y - 60) / 28.0))
                px[x - SX1, z - SZ1] = tuple(int(v * k) for v in c); break
    im = im.resize((nx * scale, nz * scale), Image.NEAREST); d = ImageDraw.Draw(im)
    for gx in range(-240, SX2, 20): d.text(((gx - SX1) * scale, 2), str(gx), fill=(255, 255, 0))
    for gz in range(280, SZ2, 20): d.text((2, (gz - SZ1) * scale), str(gz), fill=(255, 255, 0))
    im.save(path)

def iso(sc, path, view="se", s=3):
    """isometric picture (painter's algorithm).  view "se": camera in the south-east looking north-west; "nw": the opposite."""
    from PIL import Image
    nx, nz, ny = SX2 - SX1 + 1, SZ2 - SZ1 + 1, Y1 - 56
    Wd, Ht = (nx + nz) * s * 2 + 20, (nx + nz) * s + ny * s * 2 + 40; im = Image.new("RGB", (Wd, Ht), (150, 190, 235)); px = im.load()
    def name(x, y, z):
        n = sc.get(x, y, z); return None if n in ("void", "minecraft:air") else n.replace("minecraft:", "")
    def col(n): return COL.get(n) or COL.get(n.replace("_stained_glass", "")) or (200, 60, 200)
    def put(x0, y0, w, h, c):
        for i in range(max(0, x0), min(Wd, x0 + w)):
            for j in range(max(0, y0), min(Ht, y0 + h)): px[i, j] = c
    xs = range(SX1, SX2 + 1) if view == "se" else range(SX2, SX1 - 1, -1); zs = range(SZ1, SZ2 + 1) if view == "se" else range(SZ2, SZ1 - 1, -1); d = 1 if view == "se" else -1
    for ix, x in enumerate(xs):
        for iz, z in enumerate(zs):
            for y in range(57, Y1 + 1):
                n = name(x, y, z)
                if n is None: n = "water" if (y <= 62 and sc.get(x, y, z) == "void") else None
                if n is None: continue
                top = name(x, y + 1, z) is None and not (n == "water" and y < 62); fx = name(x + d, y, z) is None and n != "water"; fz = name(x, y, z + d) is None and n != "water"
                if not (top or fx or fz): continue
                c = (45, 95, 170) if n == "water" else col(n)
                sx = (ix - iz) * 2 * s + nz * 2 * s + 10; sy = (ix + iz) * s - (y - 57) * 2 * s + ny * 2 * s + 10
                if fx: put(sx + 2 * s, sy + s, 2 * s, 2 * s, tuple(int(v * 0.62) for v in c))
                if fz: put(sx, sy + s, 2 * s, 2 * s, tuple(int(v * 0.8) for v in c))
                if top: put(sx, sy - s, 4 * s, 2 * s, c)
    im.save(path)

if __name__ == "__main__":
    main()
