#!/usr/bin/env python3
"""Pandora Peaks v2 - floating mountains north of the Sky City: five big islands (layered rock, steep mossy cliffs with hanging vines, glowing undersides, ponds, spires, bulb flowers,
cherry-blossom and berry-willow trees), a scatter of floating rocks (three of them catch the waterfalls), the HOMETREE (hollow giant tree: spiral stair, four floors, branch canopy, glow-rune
floor with a lever), the HALLELUJAH SPIRE (rock column with spiral stair + summit shrine), the BANSHEE ROOST (aircraft pad with lever-controlled landing lights), the CRYSTAL GROTTO (light
sequencer with a lever), real-water waterfalls that fall into catch pools, plank rope bridges with lanterns above and under the deck, and the PANDORA GATE on the Sky City north edge.
All geometry is world coordinates (Scene) in the air.  Offline checks: walk BFS (bridges, towers, shrine, roost, grotto, gate), water leak check, floating-component check, vine support check,
light map (night).
usage: pandora_build.py <outdir> [preview]  -> structures/cw/pan_<i>_<j>.mcstructure, place_cmds.txt, chests.txt, post_place.txt (water kicks), features.json (switch positions)"""
import math, os, random, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import scene as S
from isle import vnoise
from bldg import stair, slab

def sm(a): return a * a * (3 - 2 * a)
LEAF = {"c": 'cherry_leaves ["persistent_bit"=true]', "a": 'azalea_leaves ["persistent_bit"=true]', "f": 'azalea_leaves_flowered ["persistent_bit"=true]', "j": 'jungle_leaves ["persistent_bit"=true]'}
FLOWERS = ["poppy", "dandelion", "allium", "blue_orchid", "azure_bluet", "cornflower", "oxeye_daisy", "lily_of_the_valley"]
CHESTS = []; FEAT = {}; KICKS = []; SIGNS = []
AIR = ("void", "minecraft:air")
VB = {(1, 0): 2, (-1, 0): 8, (0, 1): 4, (0, -1): 1}          # vine placed at support+d  ->  vine_direction_bits (2 west, 8 east, 4 north, 1 south: the face looking at the support)
def vine(bits): return f'vine ["vine_direction_bits"={bits}]'
def solidn(n): return n not in AIR and "water" not in n and not n.endswith(("vine", "vines", "hanging_roots", "lantern", "fence", "glass_pane", "chain", "end_rod"))

# ------------------------------------------------------------------------------------------------------------ layout (world coordinates)
ISL = {}
def set_layout(L): ISL.clear(); ISL.update(L)

class Float:
    """a floating island: ridged/terraced top, ponds, steep mossy cliff rim, cone underside from noise fields"""
    def __init__(self, name, cx, cz, top, rx, rz, depth, seed, amp=4.5, pads=(), ponds=(), terrace=0.0, cliff=5.0):
        self.name, self.cx, self.cz, self.top, self.rx, self.rz, self.depth, self.seed = name, cx, cz, top, rx, rz, depth, seed
        self.x1, self.x2 = int(cx - rx * 1.4), int(cx + rx * 1.4); self.z1, self.z2 = int(cz - rz * 1.4), int(cz + rz * 1.4)
        nx, nz = self.x2 - self.x1 + 1, self.z2 - self.z1 + 1; self.nx, self.nz = nx, nz
        xs = (np.arange(nx) + self.x1)[:, None] * np.ones((1, nz)); zs = (np.arange(nz) + self.z1)[None, :] * np.ones((nx, 1))
        d = np.hypot((xs - cx) / rx, (zs - cz) / rz)
        n = 0.6 * vnoise(nx, nz, 20, seed) + 0.3 * vnoise(nx, nz, 9, seed + 1) + 0.1 * vnoise(nx, nz, 4, seed + 2)
        dd = d + 0.34 * (n - 0.45)
        self.inside = dd < 1.0
        t = np.clip(1 - dd, 0, 1); self.t = t
        ridge = 1 - np.abs(2 * vnoise(nx, nz, 13, seed + 7) - 1)                              # crest lines
        hill = ((vnoise(nx, nz, 16, seed + 3) - 0.5) * 1.3 + (ridge - 0.5) * 0.9) * amp * sm(np.clip(t / 0.4, 0, 1))
        ht = top + hill - 2.5 * sm(np.clip((0.22 - t) / 0.22, 0, 1))
        if terrace > 0:                                                                       # stepped plateaus where a slow noise says so
            msk = vnoise(nx, nz, 30, seed + 8) > 0.5 - terrace
            ht = np.where(msk, np.round(ht / 2.0) * 2.0, ht)
        pl = []
        for (px, pz, r, y, bl) in pads: pl.append((px, pz, r, y, bl))
        self.pond_list = []
        for (px, pz, r) in ponds:                                                             # pond: rim level = local height at its centre, flat disc of r+2 round it
            yr = int(round(ht[px - self.x1, pz - self.z1])); pl.append((px, pz, r + 2.5, yr, 4)); self.pond_list.append((px, pz, r, yr))
        for (px, pz, r, y, bl) in pl:
            dp = np.hypot(xs - px, zs - pz); w = 1 - sm(np.clip((dp - r) / bl, 0, 1)); ht = ht * (1 - w) + y * w
        self.ht = np.rint(ht).astype(int)
        rough = vnoise(nx, nz, 6, seed + 4)
        thick = 4 + (depth - 4) * t ** 0.8 * (0.8 + 0.4 * rough) + cliff * (1 - sm(np.clip(t / 0.10, 0, 1)))          # cliff band at the rim, then the cone
        self.hb = self.ht - np.rint(thick).astype(int)
        self.rough = rough; self.mat = vnoise(nx, nz, 12, seed + 5); self.moss = vnoise(nx, nz, 7, seed + 6); self.mat2 = vnoise(nx, nz, 25, seed + 9)
        self.pond = np.zeros((nx, nz), dtype=bool)
        for (px, pz, r, yr) in self.pond_list:
            dp = np.hypot(xs - px, zs - pz); self.pond |= dp < r * (0.85 + 0.3 * rough)
        self.pond &= self.inside
        self.taken = set(); self.nobulb = set()
    def ins(self, x, z):
        i, j = x - self.x1, z - self.z1
        return 0 <= i < self.nx and 0 <= j < self.nz and bool(self.inside[i, j])
    def h(self, x, z): return int(self.ht[x - self.x1, z - self.z1])
    def b(self, x, z): return int(self.hb[x - self.x1, z - self.z1])
    def stone_at(self, i, j, y):                                                              # layered rock: bands of stone / andesite / tuff / calcite, deepslate near the tip
        v = (y * 0.16 + 2.4 * self.mat2[i, j] + 1.1 * self.mat[i, j]) % 1.0
        depthf = (self.ht[i, j] - y) / max(1.0, self.depth)
        if depthf > 0.62 and v > 0.45: return "deepslate"
        if v < 0.40: return "stone"
        if v < 0.62: return "andesite"
        if v < 0.80: return "tuff"
        if v < 0.88: return "calcite"
        return "stone"
    def write(self, sc, rng):
        for i in range(self.nx):
            for j in range(self.nz):
                if not self.inside[i, j]: continue
                x, z = self.x1 + i, self.z1 + j; h, b = int(self.ht[i, j]), int(self.hb[i, j]); t = self.t[i, j]
                for y in range(b, h - 3):                                                   # rock body, one block at a time so the strata show
                    st = self.stone_at(i, j, y)
                    if y == b and t > 0.30 and self.rough[i, j] < 0.22: st = "dripstone_block"
                    elif self.rough[i, j] > 0.70 and y - b < 3 and rng.random() < 0.5: st = "moss_block"
                    elif rng.random() < 0.03: st = "mossy_cobblestone" if t < 0.5 else "cobblestone"
                    sc.set(x, y, z, st)
                sc.fill(x, max(b, h - 3), z, x, h - 1, z, "dirt" if self.moss[i, j] < 0.7 else "coarse_dirt")
                if self.pond[i, j]:
                    sc.set(x, h - 2, z, "clay"); sc.fill(x, h - 1, z, x, h, z, "water")
                else:
                    sc.set(x, h, z, "moss_block" if self.moss[i, j] > 0.76 else "grass_block")
                if h - b >= 6 and (x + z) % 3 == 0 and rng.random() < 0.30:                  # underside: roots / dripstones / glow lichen / crystals / spore blossoms
                    r = rng.random()
                    if r < 0.28:                                                             # root tendrils: solid mangrove roots (hanging_roots cannot hang from each other; the lab cmp showed the chains vanish)
                        ln = rng.randint(2, 6)
                        for k in range(1, ln + 1): sc.set(x, b - k, z, "mangrove_roots")
                        sc.set(x, b - ln - 1, z, "hanging_roots")
                    elif r < 0.55:
                        n_ = rng.randint(1, 4)
                        for k in range(1, n_ + 1):
                            th = "tip" if k == n_ else ("frustum" if k == n_ - 1 else "middle")
                            sc.set(x, b - k, z, f'pointed_dripstone ["dripstone_thickness"="{th}","hanging"=true]')
                    elif r < 0.70: sc.set(x, b - 1, z, 'glow_lichen ["multi_face_direction_bits"=2]')
                    elif r < 0.83: sc.set(x, b - 1, z, 'amethyst_cluster ["minecraft:block_face"="down"]' if rng.random() < 0.6 else 'large_amethyst_bud ["minecraft:block_face"="down"]')
                    elif r < 0.90: sc.set(x, b - 1, z, "spore_blossom")
                    else:                                                                    # glowing berry curtain: bodies from the rock, head at the bottom
                        ln = rng.randint(3, 8)
                        for k in range(1, ln): sc.set(x, b - k, z, "cave_vines_body_with_berries")
                        sc.set(x, b - ln, z, 'cave_vines_head_with_berries ["growing_plant_age"=25]')
    def edge_dirs(self, i, j):
        out = []
        for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, c = i + dx, j + dz
            if not (0 <= a < self.nx and 0 <= c < self.nz) or not self.inside[a, c]: out.append((dx, dz))
        return out
    def free_disc(self, x, z, r):
        for dx in range(-r, r + 1, 2):
            for dz in range(-r, r + 1, 2):
                if (x + dx, z + dz) in self.taken or not self.ins(x + dx, z + dz): return False
        return True
    def take_disc(self, cx, cz, r):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r: self.taken.add((cx + dx, cz + dz))
    def flora(self, sc, rng, density=1.0, trees=1.0, leaf="c"):
        for i in range(self.nx):
            for j in range(self.nz):
                if not self.inside[i, j] or self.t[i, j] < 0.05: continue
                x, z = self.x1 + i, self.z1 + j
                if (x, z) in self.taken: continue
                h = int(self.ht[i, j]); top = sc.get(x, h, z)
                if self.pond[i, j]:
                    if rng.random() < 0.18 and self.t[i, j] > 0.1: sc.set(x, h + 1, z, "waterlily")
                    continue
                if "grass_block" not in top and "moss_block" not in top: continue
                near_pond = any(abs(i - a) <= 1 and abs(j - c) <= 1 and self.pond[a, c] for a in range(max(0, i - 1), min(self.nx, i + 2)) for c in range(max(0, j - 1), min(self.nz, j + 2)))
                r = rng.random()
                if near_pond and r < 0.35 and "grass_block" in top:
                    for k in range(1, rng.randint(2, 4)): sc.set(x, h + k, z, "sugar_cane")
                    continue
                if r < 0.20 * density: sc.set(x, h + 1, z, "short_grass")
                elif r < 0.26 * density: sc.set(x, h + 1, z, "fern")
                elif r < 0.30 * density: sc.set(x, h + 1, z, rng.choice(FLOWERS))
                elif r < 0.315 * density and "grass_block" in top: sc.set(x, h + 1, z, rng.choice(("azalea", "flowering_azalea")))
                elif r < 0.325 * density: sc.set(x, h + 1, z, 'moss_carpet')
                elif r < 0.332 * density: sc.set(x, h + 1, z, 'pink_petals ["growth"=%d,"minecraft:cardinal_direction"="%s"]' % (rng.randint(0, 3), rng.choice(("north", "south", "east", "west"))))
                if self.t[i, j] > 0.18 and rng.random() < 0.0065 * trees and self.free_disc(x, z, 5):
                    if rng.random() < 0.7: blossom_tree(sc, x, h, z, rng, leaf)
                    else: willow_tree(sc, x, h, z, rng)
                    self.take_disc(x, z, 4)
                elif self.t[i, j] > 0.15 and rng.random() < 0.0016 * trees and self.free_disc(x, z, 4):
                    rock_spire(sc, x, h, z, rng); self.take_disc(x, z, 3)

# ------------------------------------------------------------------------------------------------------------ plants and rocks
def ball(sc, cx, cy, cz, R, leaf, rng, core=0.7, shell=0.86, only_air=True):
    """leaf sphere: the inner core is always filled (so the crown stays connected to its log), the outer shell has holes"""
    ri = int(math.ceil(R))
    for ax in range(-ri, ri + 1):
        for ay in range(-ri, ri + 1):
            for az in range(-ri, ri + 1):
                d = math.sqrt(ax * ax + ay * ay * 1.25 + az * az)
                if d > R: continue
                if d > core * R and rng.random() > shell: continue
                cur = sc.get(cx + ax, cy + ay, cz + az)
                if cur in AIR: sc.set(cx + ax, cy + ay, cz + az, LEAF[leaf] if rng.random() < 0.985 else "shroomlight")

def line_logs(sc, a, b, log, rng=None, thick=1):
    (x0, y0, z0), (x1, y1, z1) = a, b; n = int(max(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))) or 1; cells = []
    for k in range(n + 1):
        x, y, z = round(x0 + (x1 - x0) * k / n), round(y0 + (y1 - y0) * k / n), round(z0 + (z1 - z0) * k / n)
        sc.set(x, y, z, log); cells.append((x, y, z))
        if thick > 1 and k < n * 0.7:
            for (dx, dz) in ((1, 0), (0, 1)): sc.set(x + dx, y, z + dz, log)
    return cells

def blossom_tree(sc, x, y, z, rng, leaf="c"):
    H = rng.randint(7, 12); log = "cherry_log" if leaf == "c" else "dark_oak_log"
    sc.fill(x, y + 1, z, x, y + H, z, log)
    tips = [(x, y + H, z)]
    for k in range(rng.randint(3, 4)):                                                       # branches: continuous log lines from the trunk, a leaf ball at each tip
        a = rng.random() * 6.283; L = rng.uniform(3.5, 5.5); by = y + H - rng.randint(2, 4)
        tip = (x + round(L * math.cos(a)), by + rng.randint(1, 3), z + round(L * math.sin(a)))
        line_logs(sc, (x, by, z), tip, log); tips.append(tip)
    for (tx, ty, tz) in tips: ball(sc, tx, ty, tz, rng.uniform(2.8, 3.8) if (tx, tz) != (x, z) else rng.uniform(3.8, 4.8), leaf, rng)
    for k in range(rng.randint(0, 3)):                                                       # root flare
        a = rng.random() * 6.283; sc.set(x + round(1.3 * math.cos(a)), y + 1, z + round(1.3 * math.sin(a)), log)

def willow_tree(sc, x, y, z, rng):
    """dark-oak trunk, horizontal log branches with berry vines hanging under them (glow berries), azalea crown"""
    H = rng.randint(6, 9)
    sc.fill(x, y + 1, z, x, y + H, z, "dark_oak_log"); sc.fill(x + 1, y + 1, z, x + 1, y + 2, z, "dark_oak_log"); sc.fill(x, y + 1, z + 1, x, y + 2, z + 1, "dark_oak_log")
    for k in range(4):
        a = k * math.pi / 2 + rng.random() * 0.8; L = rng.randint(4, 6); by = y + H - rng.randint(0, 2)
        cells = line_logs(sc, (x, by, z), (x + round(L * math.cos(a)), by - rng.randint(0, 1), z + round(L * math.sin(a))), "dark_oak_log")
        ex, ey, ez = cells[-1]; ball(sc, ex, ey + 1, ez, rng.uniform(2.6, 3.4), "a", rng)
        for (cx_, cy_, cz_) in cells[1:]:
            if rng.random() < 0.55:                                                          # berry curtain from the underside of the branch log
                ln = rng.randint(3, 7)
                if sc.get(cx_, cy_ - 1, cz_) in AIR:
                    for q in range(1, ln):
                        if sc.get(cx_, cy_ - q, cz_) in AIR: sc.set(cx_, cy_ - q, cz_, "cave_vines_body_with_berries")
                        else: break
                    else: sc.set(cx_, cy_ - ln, cz_, 'cave_vines_head_with_berries ["growing_plant_age"=25]')
    ball(sc, x, y + H + 1, z, rng.uniform(3.6, 4.6), "a", rng)

def rock_spire(sc, x, y, z, rng, h=None):
    """tapered stone pillar, mossy, with a few vines on the sides"""
    h = h or rng.randint(5, 12); r0 = rng.choice((2, 3)); mats = ("stone", "andesite", "tuff", "stone", "mossy_cobblestone")
    for k in range(h):
        r = r0 * (1 - k / (h + 1)) + 0.4
        for dx in range(-r0, r0 + 1):
            for dz in range(-r0, r0 + 1):
                if math.hypot(dx, dz) <= r: sc.set(x + dx, y + 1 + k, z + dz, rng.choice(mats))
    sc.set(x, y + h + 1, z, "moss_block")
    if rng.random() < 0.6: sc.set(x, y + h + 2, z, rng.choice(("azalea", "flowering_azalea")))

def vine_strip(sc, x, y, z, bits, ln, support):
    """hang a vine strip down from (x,y,z); every cell needs the support block in its own face direction (so it really stays)"""
    n = 0
    for q in range(ln):
        sx, sz = support
        if sc.get(x, y - q, z) not in AIR or not solidn(sc.get(sx, y - q, sz)): break
        sc.set(x, y - q, z, vine(bits)); n += 1
    return n

# ------------------------------------------------------------------------------------------------------------ spiral stairs / hollow tower (unchanged, walk-checked)
def tang_dir(theta):
    tx, tz = -math.sin(theta), math.cos(theta)
    return ("E" if tx > 0 else "W") if abs(tx) > abs(tz) else ("S" if tz > 0 else "N")

def spiral(sc, cx, cz, y0, y1, r_in, r_out, mat, steps=20, phase=0.0):
    ro = int(math.ceil(r_out))
    for dx in range(-ro, ro + 1):
        for dz in range(-ro, ro + 1):
            d = math.hypot(dx, dz)
            if not (r_in <= d < r_out): continue
            th = (math.atan2(dz, dx) - phase) % (2 * math.pi); s = int(th / (2 * math.pi / steps)) % steps
            thm = phase + (s + 0.5) * 2 * math.pi / steps
            y = y0 + s
            while y <= y1:
                sc.set(cx + dx, y, cz + dz, stair(mat, tang_dir(thm))); y += steps

def hollow_tower(sc, cx, cz, base, H, rfun, wall, floors, rin_stair, rout_stair, stair_mat, floor_mat, pillar_mat, glow="shroomlight", doors=((0, 1),), door_w=1, seed=1, alt_wall=None, roots=False):
    rng = random.Random(seed); steps = 20
    R0 = int(math.ceil(rfun(0))) + 2
    for y in range(base + 1, base + H + 1):
        rr = rfun(y - base); hol = rr - 1.8; ri = int(math.ceil(rr))
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                d = math.hypot(dx, dz)
                if d > rr: continue
                if d > hol:
                    r_ = rng.random()
                    blk = wall if r_ < 0.80 else (alt_wall or wall) if r_ < 0.90 else ("moss_block" if r_ < 0.96 else "mangrove_roots" if (roots and y - base < 8) else wall)
                    sc.set(cx + dx, y, cz + dz, blk)
                else: sc.set(cx + dx, y, cz + dz, "air")
    for (ddx, ddz) in doors:
        for k in range(0, int(rfun(0)) + 4):
            for w in range(-door_w, door_w + 1):
                for yy in range(base + 1, base + 5):
                    x = cx + ddx * k + (w if ddx == 0 else 0); z = cz + ddz * k + (w if ddz == 0 else 0)
                    if math.hypot(x - cx, z - cz) >= rfun(0) - 6.5: sc.set(x, yy, z, "air")
    sc.fill(cx - 1, base + 1, cz - 1, cx + 1, base + H - 1, cz + 1, "air")
    ro = int(rin_stair) + 1
    for yy in range(base + 1, base + H - 1):
        for dx in range(-ro, ro + 1):
            for dz in range(-ro, ro + 1):
                if math.hypot(dx, dz) < rin_stair - 0.4: sc.set(cx + dx, yy, cz + dz, pillar_mat if (yy - base) % 6 else glow)
    for fy in floors:
        y = base + fy
        for dx in range(-R0, R0 + 1):
            for dz in range(-R0, R0 + 1):
                d = math.hypot(dx, dz); rr = rfun(y - base)
                if rout_stair <= d <= rr - 1.8 + 0.5:
                    sc.set(cx + dx, y, cz + dz, floor_mat)
                    for k in range(1, 6): sc.set(cx + dx, y + k, cz + dz, "air")
        for a in range(4):
            th = a * math.pi / 2 + math.pi / 4; rrr = rfun(y - base) - 2.6
            sc.set(cx + round(rrr * math.cos(th)), y + 1, cz + round(rrr * math.sin(th)), "lantern")
        s_arr = (fy - 1) % steps
        for dx in range(-R0, R0 + 1):
            for dz in range(-R0, R0 + 1):
                d = math.hypot(dx, dz)
                if rout_stair <= d < rout_stair + 1.0:
                    th = math.atan2(dz, dx) % (2 * math.pi); sec = int(th / (2 * math.pi / steps)) % steps
                    if min((sec - s_arr) % steps, (s_arr - sec) % steps) <= 1: continue
                    sc.set(cx + dx, y + 1, cz + dz, "spruce_fence")
    spiral(sc, cx, cz, base + 1, base + (floors[-1] if floors else H - 6), rin_stair, rout_stair, stair_mat, steps)
    return steps

# ------------------------------------------------------------------------------------------------------------ bridges
def bridge(sc, a, b, width=5, deck="spruce_planks", step_mat="spruce", post_every=5):
    """walkable bridge a=(x,y,z) -> b; y is the walking surface (deck blocks at y-1).  Lamp posts every `post_every` cells on both rails, a chain-hung lantern under the deck every 2nd post pair."""
    (x0, y0, z0), (x1, y1, z1) = a, b
    dx, dz = x1 - x0, z1 - z0
    ax = abs(dx) >= abs(dz); L = max(abs(dx), abs(dz))
    cells = {}; prev_y = None; half = width // 2; sx = 1 if dx >= 0 else -1; sz = 1 if dz >= 0 else -1
    path = []
    for i in range(L + 1):
        t = i / L if L else 0
        c = round((z0 + dz * t) if ax else (x0 + dx * t)); a_ = (x0 + sx * i) if ax else (z0 + sz * i)
        path.append((a_, c, round(y0 + (y1 - y0) * t)))
    for k, (a_, c, y) in enumerate(path):
        rise = (prev_y is not None and y != prev_y)
        for w in range(-half, half + 1):
            x, z = (a_, c + w) if ax else (c + w, a_)
            if rise: sc.set(x, y - 1, z, stair(step_mat, ("E" if sx > 0 else "W") if ax else ("S" if sz > 0 else "N")) if y > prev_y else deck)
            else: sc.set(x, y - 1, z, deck)
            cells[(x, z)] = y
            for k2 in range(0, 5): sc.set(x, y + k2, z, "air")
        prev_y = y
    for k, (a_, c, y) in enumerate(path):
        for w in (-half, half):
            x, z = (a_, c + w) if ax else (c + w, a_)
            sc.set(x, y, z, "spruce_fence")
            if k % post_every == 0:
                sc.set(x, y + 1, z, "spruce_fence"); sc.set(x, y + 2, z, "lantern")
                if k >= post_every and (k // post_every) % 2 == 0:
                    sc.set(x, y - 2, z, "chain"); sc.set(x, y - 3, z, 'lantern ["hanging"=true]')        # under-deck light (chain hangs from the deck plank)
    return cells, path

# ------------------------------------------------------------------------------------------------------------ water: ponds are in Float; waterfalls = rim spring + catch pool
def spring(sc, isl, ang, rng):
    """rim spring: 5x5 prismarine basin of water whose outer middle cell is the spout (water source at the very rim; the cell beyond it is the air the water pours into).
    returns (spout, notch, y) or None"""
    th = math.radians(ang); dx, dz = (1 if math.cos(th) > 0.5 else -1 if math.cos(th) < -0.5 else 0), (1 if math.sin(th) > 0.5 else -1 if math.sin(th) < -0.5 else 0)
    if dx and dz: dz = 0
    x, z = isl.cx, isl.cz
    while isl.ins(x + dx, z + dz): x, z = x + dx, z + dz
    rx_, rz_ = x, z                                                                        # last inside cell = rim
    return rx_, rz_, dx, dz

def waterfall_pieces(sc, isl, rim, ydrop, rng):
    """5x5 prismarine basin whose outer side has three spout cells (water sources at the very rim); the 3 cells beyond them are open air, so the water pours straight down in a 3-wide fall"""
    rx_, rz_, dx, dz = rim
    cxb, czb = rx_ - 2 * dx, rz_ - 2 * dz
    y = isl.h(cxb, czb)
    px, pz = -dz, dx                                                                         # perpendicular
    for a in range(-2, 3):
        for b in range(-2, 3):
            x, z = cxb + a * dx + b * px, czb + a * dz + b * pz
            if a == 2 and abs(b) <= 1: sc.set(x, y, z, "water")                              # spout cells (rim)
            elif max(abs(a), abs(b)) == 2: sc.set(x, y, z, "prismarine_bricks")
            else: sc.set(x, y, z, "water")
            sc.set(x, y - 1, z, "prismarine_bricks")
    nx_, nz_ = rx_ + dx, rz_ + dz
    for k in range(0, 3):
        for b in (-2, -1, 0, 1, 2):
            for yy in range(y, y + 4): sc.set(nx_ + k * dx + b * px, yy, nz_ + k * dz + b * pz, "air" if abs(b) <= 1 or k == 0 else "air")
    spouts = [(rx_ + b * px, y, rz_ + b * pz) for b in (-1, 0, 1)]
    return dict(spout=(rx_, y, rz_), spouts=spouts, notch=(nx_, y, nz_), y=y, dx=dx, dz=dz, col=(nx_, nz_))

def catch_pool(sc, x, z, y, rng, seed):
    """a small floating rock whose top (y) carries a 5x5 pool; the waterfall column (x, z) falls into its middle-ish"""
    f = Float("W%d" % seed, x, z, y, 8, 8, 16, seed, amp=1.0, pads=((x, z, 6.5, y, 3),), cliff=3.0)
    f.write(sc, rng)
    for a in range(-4, 5):
        for b in range(-4, 5):
            px_, pz_ = x + a, z + b
            if max(abs(a), abs(b)) == 4: sc.set(px_, y, pz_, "prismarine_bricks")
            else:
                sc.set(px_, y, pz_, "water"); sc.set(px_, y - 1, pz_, "water"); sc.set(px_, y - 2, pz_, "prismarine_bricks")
    for a in range(-5, 6):                                                                   # mossy garden round the pool
        for b in range(-5, 6):
            if max(abs(a), abs(b)) == 5 and f.ins(x + a, z + b) and rng.random() < 0.5: sc.set(x + a, y + 1, z + b, rng.choice(("fern", "short_grass", "azure_bluet")))
    return f

# ------------------------------------------------------------------------------------------------------------ small pieces
def shrine(sc, cx, cz, y, rng, w=5):
    sc.fill(cx - w, y, cz - w, cx + w, y, cz + w, "smooth_stone")
    sc.fill(cx - w, y, cz - w, cx + w, y, cz - w, "chiseled_stone_bricks"); sc.fill(cx - w, y, cz + w, cx + w, y, cz + w, "chiseled_stone_bricks")
    sc.fill(cx - w, y, cz - w, cx - w, y, cz + w, "chiseled_stone_bricks"); sc.fill(cx + w, y, cz - w, cx + w, y, cz + w, "chiseled_stone_bricks")
    for (px, pz) in ((-w + 1, -w + 1), (w - 1, -w + 1), (-w + 1, w - 1), (w - 1, w - 1)):
        sc.fill(cx + px, y + 1, cz + pz, cx + px, y + 5, cz + pz, "polished_andesite"); sc.set(cx + px, y + 5, cz + pz, "chiseled_stone_bricks")
    sc.fill(cx - w, y + 6, cz - w, cx + w, y + 6, cz + w, "stone_brick_slab")
    sc.set(cx, y + 5, cz, 'lantern ["hanging"=true]'); sc.set(cx, y + 6, cz, "stone_bricks")
    sc.set(cx, y + 1, cz, "enchanting_table")
    for (px, pz) in ((-w, -w), (w, -w), (-w, w), (w, w)): sc.set(cx + px, y + 1, cz + pz, "sea_lantern")

def windows(sc, cx, cz, base, rfun, floors, wall_r_in=1.8, angles=(45, 135, 225, 315)):
    for fy in floors:
        for a in angles:
            th = math.radians(a)
            for yy in range(base + fy + 2, base + fy + 7):
                rr = rfun(yy - base)
                for dr in range(int(rr - wall_r_in) - 1, int(rr) + 2):
                    for w in (-1, 0, 1):
                        x = cx + round(dr * math.cos(th) - w * math.sin(th)); z = cz + round(dr * math.sin(th) + w * math.cos(th))
                        if math.hypot(x - cx, z - cz) > rr - wall_r_in - 0.2 and abs(w) + (yy - base - fy - 2) // 2 <= 3: sc.set(x, yy, z, "air")

def lamp_line(sc, cells, y, repeaters=()):
    """lamps at y with redstone dust on top (y+1), cells = [(x,z)]; `repeaters` = {(x,z): direction} cells that carry an unpowered repeater instead of dust (lamp stays under it)"""
    for (x, z) in cells:
        if (x, z) in repeaters:
            sc.set(x, y, z, "chiseled_polished_blackstone"); sc.set(x, y + 1, z, f'unpowered_repeater ["direction"={repeaters[(x, z)][0]},"repeater_delay"={repeaters[(x, z)][1]}]')
        else:
            sc.set(x, y, z, "redstone_lamp"); sc.set(x, y + 1, z, 'redstone_wire ["redstone_signal"=0]')

def lever_at(sc, x, y, z, axis="east_west"): sc.set(x, y, z, f'lever ["lever_direction"="up_{axis}","open_bit"=false]')

# ------------------------------------------------------------------------------------------------------------ the Hometree
def hometree(sc, cx, cz, base, rng, H=58):
    rf = lambda k: 8.6 + 5.4 * max(0.0, 1 - k / 18.0) ** 2 + 0.5 * math.sin(k * 0.45)
    floors = (14, 28, 42, 52)
    hollow_tower(sc, cx, cz, base, H, rf, "dark_oak_log", floors, 2.4, 4.6, "spruce", "dark_oak_planks", "stripped_dark_oak_log", doors=((0, 1), (-1, 0)), door_w=1, seed=5, alt_wall="stripped_dark_oak_log", roots=True)
    windows(sc, cx, cz, base, rf, floors[:3])
    for (fy, ang) in ((28, 100), (42, 280)):
        th = math.radians(ang); rr = rf(fy) - 2.7
        x, z = cx + round(rr * math.cos(th)), cz + round(rr * math.sin(th)); y = base + fy + 1
        sc.set(x, y, z, 'chest ["minecraft:cardinal_direction"="south"]'); CHESTS.append((x, y, z, "chests/simple_dungeon"))
    for dx in range(-14, 15):
        for dz in range(-14, 15):
            if math.hypot(dx, dz) <= rf(0) - 1.8 + 0.4: sc.set(cx + dx, base, cz + dz, "dark_oak_planks")
    # roots: eight buttress arms that thin out and sink into the island
    for a in range(8):
        th = a * math.pi / 4 + 0.2; r0 = rf(0)
        for k in range(0, 13):
            rx = cx + round((r0 - 1 + k) * math.cos(th)); rz = cz + round((r0 - 1 + k) * math.sin(th)); hh = max(0, 4 - k // 3)
            for w in (-1, 0, 1):
                x = rx + (w if abs(math.sin(th)) > abs(math.cos(th)) else 0); z = rz + (w if abs(math.sin(th)) <= abs(math.cos(th)) else 0)
                for yy in range(base - 1, base + hh): sc.set(x, yy, z, "dark_oak_log" if yy < base + hh - 1 or hh == 0 else "mangrove_roots")
    # canopy: eight great limbs leave the trunk below the top and rise outward; every limb ends in a leaf cloud, a big central crown closes the top; leaves keep a solid core
    top = base + H; tr = rf(H)
    tips = []
    for a in range(8):
        th = a * math.pi / 4 + 0.35; L = rng.uniform(15, 22); y0 = top - rng.randint(4, 9); rise = rng.uniform(2, 7)
        pts = []
        for k in range(0, int(L) + 1):
            f = k / L; r = tr + k * 1.0
            x, z = cx + round(r * math.cos(th)), cz + round(r * math.sin(th)); y = y0 + int(rise * f ** 0.8)
            pts.append((x, y, z))
            for (ox, oz) in ((0, 0), (1, 0), (0, 1), (1, 1)) if f < 0.5 else ((0, 0), (1, 0)): sc.set(x + ox, y, z + oz, "dark_oak_log")
            if sc.get(x, y - 1, z) in AIR and f > 0.15 and rng.random() < 0.40:
                ln = rng.randint(4, 12)
                for q in range(1, ln):
                    if sc.get(x, y - q, z) in AIR: sc.set(x, y - q, z, "cave_vines_body_with_berries")
                    else: break
                else: sc.set(x, y - ln, z, 'cave_vines_head_with_berries ["growing_plant_age"=25]')
        tips.append(pts[-1])
        ex, ey, ez = pts[-1]; ball(sc, ex, ey + 2, ez, rng.uniform(7, 10), rng.choice("cfaa"), rng, core=0.75, shell=0.80)
        mx, my, mz = pts[len(pts) // 2]; ball(sc, mx, my + 2, mz, rng.uniform(4, 6), rng.choice("cfa"), rng, core=0.75, shell=0.82)
    for a in range(6):                                                                       # second tier: shorter limbs lower down, so the crown reads as a tree and not as a hat
        th = a * math.pi / 3 + 0.8; L = rng.uniform(10, 15); y0 = top - rng.randint(16, 24); rise = rng.uniform(1, 4)
        pts = []
        for k in range(0, int(L) + 1):
            f = k / L; r = rf(y0 - base) + k * 1.0
            x, z = cx + round(r * math.cos(th)), cz + round(r * math.sin(th)); y = y0 + int(rise * f)
            pts.append((x, y, z))
            for (ox, oz) in ((0, 0), (1, 0), (0, 1), (1, 1)) if f < 0.4 else ((0, 0),): sc.set(x + ox, y, z + oz, "dark_oak_log")
            if sc.get(x, y - 1, z) in AIR and f > 0.3 and rng.random() < 0.35:
                ln = rng.randint(3, 8)
                for q in range(1, ln):
                    if sc.get(x, y - q, z) in AIR: sc.set(x, y - q, z, "cave_vines_body_with_berries")
                    else: break
                else: sc.set(x, y - ln, z, 'cave_vines_head_with_berries ["growing_plant_age"=25]')
        ex, ey, ez = pts[-1]; ball(sc, ex, ey + 2, ez, rng.uniform(5, 7.5), rng.choice("cfaj"), rng, core=0.75, shell=0.82)
        mx, my, mz = pts[len(pts) // 2]; ball(sc, mx, my + 2, mz, rng.uniform(3, 4.5), rng.choice("cfa"), rng, core=0.75, shell=0.82)
    cl = []
    for a in range(0, 360, 30):                                                              # top crown: a ring of leaf balls round the open oculus so the deck sees sky
        th = math.radians(a); x = cx + round(13 * math.cos(th)); z = cz + round(13 * math.sin(th)); ball(sc, x, top + 5, z, 6.5, rng.choice("cfa"), rng, core=0.75, shell=0.85)
    for (dx, dz) in ((-8, 0), (8, 0), (0, 8), (0, -8)): ball(sc, cx + dx, top + 9, cz + dz, 6, rng.choice("cfa"), rng, core=0.75, shell=0.85)
    # the trunk top above the deck: a log rim, open to the sky in the middle
    for a in range(0, 360, 3):
        th = math.radians(a)
        for rr in (tr - 1.2, tr - 0.2): sc.set(cx + round(rr * math.cos(th)), top + 1, cz + round(rr * math.sin(th)), "dark_oak_log")
    # deck rail
    y = base + floors[-1]; hr = rf(floors[-1]) - 1.8
    for a in range(0, 360, 6):
        th = math.radians(a); x = cx + round((hr - 0.3) * math.cos(th)); z = cz + round((hr - 0.3) * math.sin(th)); sc.set(x, y + 1, z, "spruce_fence")
    for sgn in (-1, 1):                                                                       # lamp posts either side of the door path
        lx_, lz_ = cx + sgn * 4, cz + int(rf(0)) + 3
        if sc.get(lx_, base, lz_) not in AIR: sc.fill(lx_, base + 1, lz_, lx_, base + 3, lz_, "spruce_fence"); sc.set(lx_, base + 4, lz_, "lantern")
    # ---- glow-rune cross on the ground floor (lever switch): lamps flush in the floor, dust on top, hub lever on the hall axis between the door and the stair
    hub = (cx, cz + 8); y = base
    arms = []
    arms += [(hub[0] + k, hub[1]) for k in range(1, 9)] + [(hub[0] - k, hub[1]) for k in range(1, 9)]
    arms += [(hub[0], hub[1] + k) for k in range(1, 5)] + [(hub[0], hub[1] - k) for k in range(1, 4)]
    lamp_line(sc, arms, y)
    sc.set(hub[0], y, hub[1], "stripped_dark_oak_log")                                       # hub plinth
    lever_at(sc, hub[0], y + 1, hub[1], "east_west")
    sc.set(hub[0] + 1, y + 2, hub[1] + 1, "air")
    FEAT["hometree_runes"] = dict(lever=(hub[0], y + 1, hub[1]), lamps=len(arms), sign=(hub[0] - 1, y + 1, hub[1] + 1))
    SIGNS.append(("Hometree rune lever", hub[0] - 1, y + 1, hub[1] + 1, "S", "spruce", "RUNE LIGHTS", "Lever: glow floor", "Hometree hall", "Flip the lever"))
    return dict(door=(cx, base + 1, cz + int(rf(0)) + 3), floors=[(cx, base + f + 1, cz + round(rf(f) - 2.2)) for f in floors], top=(cx + round(rf(floors[-1]) - 2.2), base + floors[-1] + 1, cz), rf=rf, hub=(hub[0], base + 1, hub[1]), H=H)

def spire(sc, cx, cz, base, rng, H=52):
    rf = lambda k: 10.2 - 2.8 * (k / H) + 0.7 * math.sin(k * 0.55)
    floors = (H - 4,)
    hollow_tower(sc, cx, cz, base, H, rf, "stone", floors, 2.2, 4.3, "stone_brick", "stone_bricks", "polished_andesite", doors=((1, 0),), door_w=1, seed=9)
    for y in range(base + 1, base + H + 1):
        rr = rf(y - base)
        for a in range(0, 360, 2):
            th = math.radians(a)
            for dr in (rr - 1.2, rr - 0.3):
                x, z = cx + round(dr * math.cos(th)), cz + round(dr * math.sin(th))
                if sc.get(x, y, z) == "minecraft:stone":
                    r = rng.random()
                    if r < 0.18: sc.set(x, y, z, "andesite")
                    elif r < 0.30: sc.set(x, y, z, "tuff")
                    elif r < 0.36 and y - base < 30: sc.set(x, y, z, "moss_block")
    fy = base + floors[-1]; hr = rf(floors[-1]) - 1.8
    sc.set(cx - round(hr - 1.5), fy + 1, cz, "enchanting_table")
    for (dx, dz) in ((-1, -1), (-1, 1)): sc.set(cx - round(hr - 1.5), fy + 1, cz + 2 * dz, "sea_lantern")
    sc.set(cx, fy + 3, cz, "air")
    # roof: a closed stone-brick cap with an oculus so the summit room is not open to the weather, and a lantern beacon on top
    for dx in range(-12, 13):
        for dz in range(-12, 13):
            d = math.hypot(dx, dz)
            if d <= rf(H) + 0.3 and d > 3.2 and sc.get(cx + dx, base + H + 1, cz + dz) in AIR: sc.set(cx + dx, base + H + 1, cz + dz, "stone_bricks")
    # vines on the outside of the shell: every strip cell keeps a stone block behind it
    nv = 0
    for y in range(base + 6, base + H - 2, 1):
        rr = rf(y - base)
        for a in range(0, 360, 4):
            if rng.random() > 0.05: continue
            th = math.radians(a); vx, vz = cx + round((rr + 1.2) * math.cos(th)), cz + round((rr + 1.2) * math.sin(th)); sx_, sz_ = cx + round((rr - 0.4) * math.cos(th)), cz + round((rr - 0.4) * math.sin(th))
            dx, dz = vx - sx_, vz - sz_
            if abs(dx) + abs(dz) != 1 or (dx, dz) not in VB: continue
            nv += vine_strip(sc, vx, y, vz, VB[(dx, dz)], rng.randint(3, 11), (sx_, sz_))
    return dict(door=(cx + int(rf(0)) + 3, base + 1, cz), top=(cx - round(hr - 2.0), fy + 1, cz + 3), rf=rf, H=H)

# ------------------------------------------------------------------------------------------------------------ crystal grotto (a chamber inside island E, stair shaft from the surface)
def grotto(sc, isl, rng, entrance_dx=-21):
    ex, ez = isl.cx, isl.cz; yf = isl.top - 13
    R, RY = 9, 7
    for dx in range(-R - 1, R + 2):
        for dz in range(-R - 1, R + 2):
            d2 = (dx * dx + dz * dz) / (R * R)
            for yy in range(yf, yf + RY + 3):
                e = d2 + ((yy - (yf + 1)) / RY) ** 2
                if yy == yf and d2 <= 1.0: sc.set(ex + dx, yy, ez + dz, "calcite" if rng.random() < 0.8 else "smooth_quartz")
                elif yy > yf and e <= 1.0: sc.set(ex + dx, yy, ez + dz, "air")
                elif yy >= yf and e <= 1.35:
                    r = rng.random()
                    sc.set(ex + dx, yy, ez + dz, "sea_lantern" if r < 0.05 else ("purple_stained_glass" if r < 0.10 else ("budding_amethyst" if r < 0.16 else "amethyst_block")))
    for ax in (-1, 0, 1):
        for az in (-1, 0, 1): sc.set(ex + ax, yf, ez + az, "water")
    for ax in range(-2, 3):
        for az in range(-2, 3):
            if max(abs(ax), abs(az)) == 2: sc.set(ex + ax, yf, ez + az, "polished_diorite")
    for ax in range(-1, 2):
        for az in range(-1, 2): sc.set(ex + ax, yf - 1, ez + az, "polished_diorite")
    # ---- crystal light sequencer: two mirrored rows of lamps (north and south of the pool) fed from a lever on the east wall; a repeater every 2 cells (4 ticks each) makes the light run along the row
    ys = yf
    for sgn in (-1, 1):
        zrow = ez + sgn * 6; cells = [(ex - 5 + k, zrow) for k in range(0, 11)]
        reps = {}
        for k, (x, z) in enumerate(cells):
            if k % 2 == 1: reps[(x, z)] = (1, 3)                                             # flow east, 4 redstone ticks each
        # row feeds from the west end: a dust bus from the lever at (ex-8, ez) runs to the row ends
        lamp_line(sc, cells, ys, reps)
        for z in range(min(zrow, ez), max(zrow, ez) + 1):
            if z != zrow and z != ez: sc.set(ex - 5, ys + 1, z, 'redstone_wire ["redstone_signal"=0]')
    for z in range(ez - 5, ez + 6):                                                          # the bus: x = ex-5 column from the south row start to the north row start
        sc.set(ex - 5, ys + 1, z, 'redstone_wire ["redstone_signal"=0]')
    sc.set(ex - 6, ys + 1, ez, 'redstone_wire ["redstone_signal"=0]'); sc.set(ex - 6, ys, ez, "stone_bricks")
    sc.set(ex - 7, ys, ez, "stone_bricks"); lever_at(sc, ex - 7, ys + 1, ez, "east_west")
    FEAT["grotto_show"] = dict(lever=(ex - 7, ys + 1, ez), rows=[(ex - 5, ez - 6, ex + 5, ez - 6), (ex - 5, ez + 6, ex + 5, ez + 6)])
    SIGNS.append(("Grotto light show lever", ex - 7, ys + 1, ez + 1, "E", "spruce", "CRYSTAL SHOW", "Lever: light show", "Flip to run", "the lights"))
    for k in range(10):
        a = rng.random() * 6.283; r = rng.uniform(4, 7.5); x, z = ex + round(r * math.cos(a)), ez + round(r * math.sin(a))
        if sc.get(x, yf + 1, z) in ("minecraft:air",):
            n_ = rng.randint(1, 2)
            for q in range(n_): sc.set(x, yf + 1 + q, z, f'pointed_dripstone ["dripstone_thickness"="{"tip" if q == n_ - 1 else "frustum"}","hanging"=false]')
    for (dx, dz, face) in ((6, -4, "west"), (6, 4, "west")):
        x, z = ex + dx, ez + dz; sc.set(x, yf + 1, z, f'chest ["minecraft:cardinal_direction"="{face}"]'); CHESTS.append((x, yf + 1, z, "chests/simple_dungeon"))
    # entrance stair shaft from the surface (west), 3 wide, with a real roof and wall lamps
    x0 = ex + entrance_dx; n = isl.h(x0, ez) - yf
    for i in range(n + 1):
        x = x0 + i; yst = isl.h(x0, ez) - i
        for w in (-1, 0, 1):
            for yy in range(yst, yst + 5): sc.set(x, yy, ez + w, "air")
            sc.set(x, yst, ez + w, stair("stone_brick", "W") if i < n else "calcite"); sc.set(x, yst - 1, ez + w, "stone_bricks")
            sc.set(x, yst + 5, ez + w, "stone_bricks")                                       # roof
        for w in (-2, 2):
            for yy in range(yst - 1, yst + 6): sc.set(x, yy, ez + w, "stone_bricks")
        if i % 4 == 2:
            for w in (-1, 1): sc.set(x, yst + 4, ez + w, "sea_lantern")
    for w in (-2, 2): [sc.set(x0 - 1, yy, ez + w, "chiseled_stone_bricks") for yy in range(isl.h(x0, ez), isl.h(x0, ez) + 5)]
    sc.fill(x0 - 1, isl.h(x0, ez) + 5, ez - 2, x0 - 1, isl.h(x0, ez) + 5, ez + 2, "chiseled_stone_bricks")
    sc.fill(x0, isl.h(x0, ez) + 5, ez - 2, x0, isl.h(x0, ez) + 5, ez + 2, "stone_bricks")
    SIGNS.append(("Crystal Grotto", x0 - 2, isl.h(x0, ez) + 1, ez - 3, "W", "spruce", "CRYSTAL GROTTO", "Island E stair", f"{ex}, {yf}, {ez}", "Light show inside"))
    return dict(door=(x0 - 3, isl.h(x0, ez) + 1, ez), floor=(ex + 4, yf + 1, ez + 0), chests=[(ex + 6, yf + 1, ez - 4)], n=n, lever=(ex - 7, ys + 1, ez), yf=yf)

def roost(sc, isl, rng, r=11, avoid=()):
    cx, cz, y = isl.cx, isl.cz, isl.top
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = math.hypot(dx, dz)
            if d <= r: sc.set(cx + dx, y, cz + dz, "smooth_basalt" if d < r - 1 else "polished_blackstone")
            if d <= r: [sc.set(cx + dx, yy, cz + dz, "air") for yy in range(y + 1, y + 7)]
    for a in range(0, 360, 30):
        th = math.radians(a); x, z = cx + round((r - 0.5) * math.cos(th)), cz + round((r - 0.5) * math.sin(th)); sc.set(x, y + 1, z, "end_rod")
    sc.fill(cx - 4, y, cz - 1, cx + 4, y, cz + 1, "white_concrete"); sc.fill(cx - 4, y, cz - 4, cx - 3, y, cz + 4, "white_concrete"); sc.fill(cx + 3, y, cz - 4, cx + 4, y, cz + 4, "white_concrete")
    for (px, pz) in ((-r - 3, -6), (-r - 3, 6), (r + 3, -6), (r + 3, 6)):
        if isl.ins(cx + px, cz + pz) and all(math.hypot(cx + px - ax, cz + pz - az) > 8 for (ax, az) in avoid):
            sc.fill(cx + px, y + 1, cz + pz, cx + px, y + 8, cz + pz, "polished_andesite"); sc.set(cx + px, y + 9, cz + pz, "chiseled_stone_bricks"); sc.set(cx + px, y + 10, cz + pz, "sea_lantern")
    # ---- landing lights (lever switch): two lamp strips along the pad edges (x = cx-6 and cx+6, z = cz-8..cz+7) fed by a bus from a lever on the south rim; a repeater per strip start and mid-way
    yb = y; zb = cz + 9; lx = cx
    bus = [(lx + k, zb) for k in range(-5, 6) if k != 0]
    for (x, z) in bus: sc.set(x, yb + 1, z, 'redstone_wire ["redstone_signal"=0]')
    sc.set(lx, yb, zb, "stripped_dark_oak_log"); lever_at(sc, lx, yb + 1, zb, "east_west")
    # the bus carries 5 cells to each strip start; strips run north (-z) from z = cz+8
    strips = {}
    for sx in (-6, 6):
        cells = [(cx + sx, cz + 8 - k) for k in range(0, 16)]
        reps = {(cx + sx, cz + 7): (0, 0), (cx + sx, cz - 1): (0, 0)}                       # direction 0 = flow north
        lamp_line(sc, cells, yb, reps); strips[sx] = cells
        sc.set(cx + sx, yb + 1, zb, 'redstone_wire ["redstone_signal"=0]')                   # bus meets the strip start from the south
        for z in range(cz + 9, zb + 1): sc.set(cx + sx, yb + 1, z, 'redstone_wire ["redstone_signal"=0]')
    FEAT["roost_lights"] = dict(lever=(lx, yb + 1, zb), strips={str(k): v[0] + v[-1] for k, v in strips.items()}, sign=(lx - 1, yb + 1, zb + 1))
    SIGNS.append(("Roost landing lights lever", lx - 1, yb + 1, zb + 1, "S", "darkoak", "LANDING LIGHTS", "Lever: pad lights", "Banshee Roost", "Flip to switch"))
    return dict(center=(cx, y + 1, cz), lever=(lx, yb + 1, zb))

def small_rock(sc, name, cx, cz, top, r, depth, seed, rng):
    f = Float(name, cx, cz, top, r, r, depth, seed, amp=1.5, cliff=3.0)
    f.write(sc, rng); f.flora(sc, rng, density=0.7, trees=0.6, leaf="c" if seed % 2 else "f")
    return f

# ------------------------------------------------------------------------------------------------------------ the Pandora gate (Sky City north edge)
def gate(sc, x0, z_edge, rng):
    """quartz + glass arch over the bridge head on the Sky City plate: posts at x0-4 / x0+4 on z_edge+1..+2, 9 high, lintel, sea-lantern strips, hanging lanterns; sign pairs by SIGNS"""
    y = 181
    for sx in (-4, 4):
        for dz in (0, 1):
            x = x0 + sx; z = z_edge + dz
            sc.fill(x, y, z, x, y + 8, z, "quartz_pillar"); sc.set(x, y + 9, z, "chiseled_quartz_block"); sc.set(x, y, z, "chiseled_quartz_block")
        sc.set(x, y + 3, z_edge - 1 + 0, "sea_lantern") if False else None
        sc.set(x0 + sx, y + 4, z_edge + 2, "sea_lantern"); sc.set(x0 + sx, y + 6, z_edge + 2, "sea_lantern")
    for dx in range(-5, 6):                                                                   # lintel: two rows, glass infill, glowing underside
        for dz in (0, 1):
            sc.set(x0 + dx, y + 10, z_edge + dz, "smooth_quartz")
            if abs(dx) <= 3: sc.set(x0 + dx, y + 9, z_edge + dz, "light_blue_stained_glass" if abs(dx) != 0 else "light_blue_stained_glass")
        sc.set(x0 + dx, y + 11, z_edge, "quartz_slab"); sc.set(x0 + dx, y + 11, z_edge + 1, "quartz_slab")
    for dx in (-2, 0, 2): sc.set(x0 + dx, y + 8, z_edge, 'lantern ["hanging"=true]')
    for dx in (-3, 3): sc.set(x0 + dx, y + 8, z_edge + 1, 'lantern ["hanging"=true]')
    for dx in range(-3, 4): sc.set(x0 + dx, y + 9, z_edge + 1, "sea_lantern") if dx in (-3, 0, 3) else None
    SIGNS.append(("Pandora Gate", x0 - 6, y, z_edge + 4, "S", "birch", "PANDORA PEAKS", "Floating islands", "bridge north", f"{x0}, 197, -270"))

# ------------------------------------------------------------------------------------------------------------ layout + build
PLATE_Y = 181                                       # walking surface (feet) on the Sky City island; its north edge is the glass-pane rail at z = -216 (quartz y180)
PLATE = {"A": (168, -215), "D": (92, -215), "E": (240, -215)}
LAYOUT = {   # name: (cx, cz, top, rx, rz, depth, seed)
    "A": (168, -300, 196, 46, 42, 78, 11), "D": (92, -262, 188, 22, 20, 40, 12), "E": (240, -262, 186, 30, 26, 46, 13),
    "B": (72, -352, 214, 26, 24, 96, 14), "C": (262, -348, 190, 32, 28, 58, 15)}
ROCKS = [(28, -300, 202, 8, 18, 21), (118, -384, 224, 9, 20, 22), (205, -394, 210, 7, 16, 23), (330, -296, 198, 10, 22, 24), (335, -380, 216, 6, 14, 25), (28, -384, 194, 7, 14, 26), (48, -238, 192, 7, 14, 27), (322, -238, 190, 8, 16, 28)]
BRIDGES = [("plate", "A"), ("plate", "D"), ("plate", "E"), ("D", "A"), ("E", "A"), ("A", "B"), ("A", "C")]
TREE = (162, -292)                                  # Hometree centre on island A
SPIRE = (72, -352)                                  # Hallelujah Spire centre on island B
PONDS = {"A": [(168, -326, 6), (192, -300, 5)], "C": [(275, -355, 5)], "E": [(258, -270, 4)]}
SPRINGS = [("C", 20, 26), ("C", 150, 24), ("A", 250, 28)]        # island, direction angle, drop to the catch pool
WIDTH_SKY = (72, 264)

def landing(L, tx, tz, k=0.72):
    cx, cz, top, rx, rz, depth, seed = L
    dx, dz = tx - cx, tz - cz; s = k / math.hypot(dx / rx, dz / rz)
    return round(cx + s * dx), round(cz + s * dz)

def build(out, preview=False, seed=7):
    global CHESTS, FEAT, KICKS, SIGNS
    CHESTS.clear(); FEAT.clear(); KICKS.clear(); SIGNS.clear()
    rng = random.Random(seed)
    X1, Z1, X2, Z2, Y0, Y1 = 10, -420, 380, -190, 100, 282
    sc = S.Scene(X1, Z1, X2, Z2, Y0, Y1)
    bl = {}
    pads = {k: [] for k in LAYOUT}
    for (u, v) in BRIDGES:
        if u == "plate": a_ = (PLATE[v][0], PLATE_Y, PLATE[v][1])
        else:
            lx, lz = landing(LAYOUT[u], LAYOUT[v][0], LAYOUT[v][1]); a_ = (lx, LAYOUT[u][2] + 1, lz); pads[u].append((lx, lz, 6, LAYOUT[u][2], 5))
        bx, bz = landing(LAYOUT[v], a_[0], a_[2]); b_ = (bx, LAYOUT[v][2] + 1, bz); pads[v].append((bx, bz, 6, LAYOUT[v][2], 5))
        bl[(u, v)] = (a_, b_)
    pads["A"].append((TREE[0], TREE[1], 17, LAYOUT["A"][2], 7)); pads["B"].append((SPIRE[0], SPIRE[1], 13, LAYOUT["B"][2], 6))
    pads["D"].append((LAYOUT["D"][0], LAYOUT["D"][1], 13, LAYOUT["D"][2], 5)); pads["E"].append((LAYOUT["E"][0] - 20, LAYOUT["E"][1], 6, LAYOUT["E"][2], 4))
    # rim springs: flat pad at the spout so the basin sits level
    spr = []
    for (k, ang, drop) in SPRINGS:
        L = LAYOUT[k]; th = math.radians(ang); dx, dz = (1 if math.cos(th) > 0.5 else -1 if math.cos(th) < -0.5 else 0), (1 if math.sin(th) > 0.5 else -1 if math.sin(th) < -0.5 else 0)
        if dx and dz: dz = 0
        spr.append((k, ang, drop, dx, dz))
    isl = {}
    # first pass: build the Float objects without the spring pads to find their rim cells
    tmp = {}
    for k, (cx, cz, top, rx, rz, depth, seed_) in LAYOUT.items():
        tmp[k] = Float(k, cx, cz, top, rx, rz, depth, seed_, pads=pads[k], ponds=PONDS.get(k, ()), terrace=0.12 if k in ("A", "C") else 0.0)
    rims = []
    for (k, ang, drop, dx, dz) in spr:
        f = tmp[k]; x, z = f.cx, f.cz
        while f.ins(x + dx, z + dz): x, z = x + dx, z + dz
        rims.append((k, x, z, dx, dz, drop)); pads[k].append((x - 2 * dx, z - 2 * dz, 3.6, f.h(x - 2 * dx, z - 2 * dz), 3))
    for k, (cx, cz, top, rx, rz, depth, seed_) in LAYOUT.items():
        f = Float(k, cx, cz, top, rx, rz, depth, seed_, pads=pads[k], ponds=PONDS.get(k, ()), terrace=0.12 if k in ("A", "C") else 0.0)
        f.write(sc, rng); isl[k] = f
    isl["A"].take_disc(TREE[0], TREE[1], 19); isl["B"].take_disc(SPIRE[0], SPIRE[1], 14); isl["D"].take_disc(LAYOUT["D"][0], LAYOUT["D"][1], 15); isl["E"].take_disc(LAYOUT["E"][0] - 20, LAYOUT["E"][1], 7)
    for (u, v), (a_, b_) in bl.items():
        if u in isl: isl[u].take_disc(a_[0], a_[2], 7)
        isl[v].take_disc(b_[0], b_[2], 7)
    for (k, x, z, dx, dz, drop) in rims: isl[k].take_disc(x - 2 * dx, z - 2 * dz, 5)
    for k, f in isl.items():
        for (px, pz, r, yr) in f.pond_list: f.take_disc(px, pz, r + 2)
    for k, f in isl.items(): f.flora(sc, rng, density=1.0, trees=1.0, leaf={"A": "f", "B": "c", "C": "c", "D": "f", "E": "c"}[k])
    info = {}
    info["tree"] = hometree(sc, TREE[0], TREE[1], isl["A"].top, rng)
    info["spire"] = spire(sc, SPIRE[0], SPIRE[1], isl["B"].top, rng)
    info["roost"] = roost(sc, isl["D"], rng, avoid=[(pt[0], pt[2]) for (u, v), (a_, b_) in bl.items() for pt in (a_, b_)])
    info["grotto"] = grotto(sc, isl["E"], rng)
    rocks = []
    for (name, cx, cz, top, r, depth, seed_) in [("R%d" % i, *r_) for i, r_ in enumerate(ROCKS)]: rocks.append(small_rock(sc, name, cx, cz, top, r, depth, seed_, rng))
    # waterfalls: rim spring + catch pool rock below
    wfs = []
    for (k, x, z, dx, dz, drop) in rims:
        f = isl[k]; w = waterfall_pieces(sc, f, (x, z, dx, dz), drop, rng)
        px, pz = w["col"]; ypool = w["y"] - drop
        cp = catch_pool(sc, px + dx * 3, pz + dz * 3, ypool, rng, 40 + len(wfs)); rocks.append(cp)
        w["pool"] = (px + dx * 3, ypool, pz + dz * 3); wfs.append(w)
        for b in (-1, 0, 1): KICKS.append((px - b * dz, w["y"], pz + b * dx))
    info["waterfalls"] = wfs
    # bridges
    br = {}
    for (u, v) in BRIDGES:
        a, b = bl[(u, v)]
        cells, path = bridge(sc, a, b); br[(u, v)] = (a, b, len(path), cells)
    info["bridges"] = br; info["ends"] = bl; info["isl"] = isl; info["rocks"] = ROCKS; info["rockobjs"] = rocks
    for (u, v), (a_, b_) in bl.items():                                                      # no bulb flowers in the bridge approaches or the spring basins
        for (kk, pt) in ((u, a_), (v, b_)):
            if kk in isl:
                for dx in range(-5, 6):
                    for dz in range(-5, 6): isl[kk].nobulb.add((pt[0] + dx, pt[2] + dz))
    for (k, x, z, dx, dz, drop) in rims:
        for ax in range(-5, 6):
            for az in range(-5, 6): isl[k].nobulb.add((x - 2 * dx + ax, z - 2 * dz + az))
    gate(sc, PLATE["A"][0], -216, rng)
    # vine curtains on the cliffs: every cell has its own stone behind it
    nv = 0
    for k, f in list(isl.items()) + [(r.name, r) for r in rocks]:
        for i in range(f.nx):
            for j in range(f.nz):
                if not f.inside[i, j] or f.t[i, j] > 0.38 or rng.random() > 0.16: continue
                x, z = f.x1 + i, f.z1 + j; h, b = f.ht[i, j], f.hb[i, j]
                if any(k == f.name and math.hypot(x - rx_, z - rz_) < 8 for (k, rx_, rz_, _dx, _dz, _dr) in rims): continue          # keep the waterfall spouts free of vines
                for (dx, dz) in f.edge_dirs(i, j):
                    vx, vz = x + dx, z + dz; bits = VB[(dx, dz)]
                    if sc.get(vx, h - 1, vz) not in AIR: continue
                    nv += vine_strip(sc, vx, h - rng.randint(1, 2), vz, bits, rng.randint(3, 11), (x, z))
    info["vines"] = nv
    bulbs = light_fill(sc, info, rng)
    info["bulbs"] = bulbs
    return sc, info

BULB_CAPS = ("verdant_froglight", "pearlescent_froglight", "ochre_froglight")
LIGHT_SRC = {"sea_lantern": 15, "lantern": 15, "shroomlight": 15, "end_rod": 14, "glowstone": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "ochre_froglight": 15,
             "cave_vines_head_with_berries": 14, "cave_vines_body_with_berries": 14, "glow_lichen": 7, "amethyst_cluster": 5, "large_amethyst_bud": 4, "lit_redstone_lamp": 15}
def light_map(sc, islands):
    """approximate night block light over walkable top cells of every island: 15 - Manhattan distance to the nearest source (occlusion ignored = optimistic).  returns (cells dict (x,z)->(y, light))"""
    srcs = []
    W = None
    # collect sources by scanning the Scene pieces' palettes
    for (i, j), s in sc.t.items():
        ox, oz = sc.x1 + i * sc.P, sc.z1 + j * sc.P
        ids = {}
        for k, (nm, st) in enumerate(s.palette):
            n = nm.replace("minecraft:", "")
            if n in LIGHT_SRC: ids[k] = LIGHT_SRC[n]
        if not ids: continue
        arr = np.array(s.cells, dtype=np.int32).reshape(s.sx, s.sy, s.sz)
        for kid, lv in ids.items():
            xs, ys, zs = np.nonzero(arr == kid)
            for a, b, c in zip(xs, ys, zs): srcs.append((ox + int(a), sc.y0 + int(b), oz + int(c), lv))
    return srcs

def light_fill(sc, info, rng, target=6, maxn=400):
    """plant bulb-flowers (bamboo stem + froglight cap) on dark open ground cells of every island until each walkable cell has light >= target (optimistic estimate)"""
    srcs = light_map(sc, info["isl"])
    S_ = np.array([(x, y, z, lv) for (x, y, z, lv) in srcs], dtype=np.int32) if srcs else np.zeros((0, 4), dtype=np.int32)
    placed = []
    for k, f in info["isl"].items():
        cells = []
        for i in range(f.nx):
            for j in range(f.nz):
                if not f.inside[i, j] or f.t[i, j] < 0.06 or f.pond[i, j]: continue
                x, z = f.x1 + i, f.z1 + j; y = int(f.ht[i, j])
                if (x, z) in f.nobulb: continue
                n = sc.get(x, y, z); a = sc.get(x, y + 1, z)
                if ("grass_block" in n or "moss_block" in n) and (a in AIR or a.endswith(("short_grass", "fern", "moss_carpet"))): cells.append((x, y, z))
        if not cells: continue
        C = np.array(cells, dtype=np.int32); L = np.zeros(len(cells), dtype=np.int32)
        if len(S_):
            for (sx, sy, sz, lv) in S_:
                if sx < f.x1 - 16 or sx > f.x2 + 16 or sz < f.z1 - 16 or sz > f.z2 + 16: continue
                d = np.abs(C[:, 0] - sx) + np.abs(C[:, 1] + 1 - sy) + np.abs(C[:, 2] - sz); L = np.maximum(L, lv - d)
        order = list(range(len(cells))); rng.shuffle(order); n_placed = 0
        for idx in order:
            if L[idx] >= target: continue
            x, y, z = cells[idx]
            if (x, z) in f.taken and False: continue
            hh = rng.randint(1, 3); cap = rng.choice(BULB_CAPS)
            # stem of bamboo (needs soil) + cap
            for q in range(1, hh + 1): sc.set(x, y + q, z, "bamboo")
            sc.set(x, y + hh + 1, z, cap); placed.append((x, y + hh + 1, z)); n_placed += 1
            d = np.abs(C[:, 0] - x) + np.abs(C[:, 1] + 1 - (y + hh + 1)) + np.abs(C[:, 2] - z); L = np.maximum(L, 15 - d)
            if n_placed >= maxn: break
    return placed

def leak_check(sc, spouts=()):
    """every water cell must be held: sides and bottom solid or water, except the designed spouts (notch side) ; returns list of leaks"""
    leaks = []
    for (i, j), s in sc.t.items():
        ox, oz = sc.x1 + i * sc.P, sc.z1 + j * sc.P
        wid = [k for k, (nm, st) in enumerate(s.palette) if nm == "minecraft:water"]
        if not wid: continue
        arr = np.array(s.cells, dtype=np.int32).reshape(s.sx, s.sy, s.sz)
        for kid in wid:
            for a, b, c in zip(*np.nonzero(arr == kid)):
                x, y, z = ox + int(a), sc.y0 + int(b), oz + int(c)
                for (dx, dy, dz) in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
                    n = sc.get(x + dx, y + dy, z + dz)
                    if (x, y, z, dx, dz) in spouts and dy == 0: continue
                    if n in AIR or n in ("minecraft:short_grass", "minecraft:fern") or n.endswith(("vine", "vines", "flower")): leaks.append((x, y, z, dx, dy, dz)); break
    return leaks

def check(sc, info):
    from scene import Walk
    w = Walk(sc.get, jump=True)
    a = info["ends"][("plate", "A")][0]; start = (a[0], a[1], a[2])
    reach = w.reach(start, limit=1200000)
    print("reachable cells:", len(reach))
    probes = []
    for (u, v), (pa, pb, n, c) in info["bridges"].items(): probes += [(f"bridge {u}->{v} end", pb), (f"bridge {u}->{v} start", pa)]
    t = info["tree"]; probes += [("tree door", t["door"])] + [(f"tree floor{i}", f) for i, f in enumerate(t["floors"])] + [("tree top", t["top"])]
    hx, hy, hz = t["hub"]; probes += [("tree rune hub", (hx, hy + 1, hz))]
    s = info["spire"]; probes += [("spire door", s["door"]), ("spire top", s["top"])]
    g = info["grotto"]; probes += [("grotto door", g["door"]), ("grotto floor", g["floor"]), ("grotto lever", (g["lever"][0] + 1, g["lever"][1], g["lever"][2]))]
    r = info["roost"]; probes += [("roost", r["center"]), ("roost lever", (r["lever"][0], r["lever"][1], r["lever"][2] + 1))]
    probes += [("gate island side", (PLATE["A"][0], PLATE_Y, -217))]
    bad = 0
    for label, (x, y, z) in probes:
        ok = any((x, yy, z) in reach for yy in (y, y - 1, y + 1))
        print(f"  {'ok ' if ok else 'FAIL'} {label} {(x, y, z)}")
        bad += not ok
    spouts = {(sx_, sy_, sz_, w["dx"], w["dz"]) for w in info["waterfalls"] for (sx_, sy_, sz_) in w["spouts"]}
    leaks = leak_check(sc, spouts)
    print("water leaks:", len(leaks), leaks[:8])
    # bridge clearance: 3 free cells above every deck cell (void/air/fence-lantern posts allowed on the rails)
    clip = 0
    for (u, v), (pa, pb, n, cells) in info["bridges"].items():
        for (x, z), y in cells.items():
            for q in range(0, 3):
                nm = sc.get(x, y + q, z)
                if nm not in AIR and not nm.endswith(("fence", "lantern")): clip += 1; print("   bridge clip", (u, v), (x, y + q, z), nm); break
    print("bridge clips:", clip)
    return bad + len(leaks) + clip

def vine_check(sc):
    """every vine must have a solid block on the face its bits name (or a vine above carrying the same bit)"""
    bad = []; n = 0
    BD = {1: (0, 1), 2: (-1, 0), 4: (0, -1), 8: (1, 0)}
    for (i, j), s in sc.t.items():
        ox, oz = sc.x1 + i * sc.P, sc.z1 + j * sc.P
        vid = {k: st.get("vine_direction_bits", 0) for k, (nm, st) in enumerate(s.palette) if nm == "minecraft:vine"}
        if not vid: continue
        arr = np.array(s.cells, dtype=np.int32).reshape(s.sx, s.sy, s.sz)
        for kid, bits in vid.items():
            for a, b, c in zip(*np.nonzero(arr == kid)):
                x, y, z = ox + int(a), sc.y0 + int(b), oz + int(c); n += 1; ok = False
                for bit, (dx, dz) in BD.items():
                    if bits & bit and solidn(sc.get(x + dx, y, z + dz)): ok = True
                if not ok: bad.append((x, y, z, bits))
    return n, bad

def comp_check(sc):
    sys.path.insert(0, "/var/tmp/sky-pandora")
    from viewlib import world_array
    import comp
    W, names = world_array(sc)
    cs = comp.components(W, names)
    return W, names, cs

def preview_png(sc, info, path):
    from PIL import Image
    X1, Z1, X2, Z2 = sc.x1, sc.z1, sc.x2, sc.z2
    im = Image.new("RGB", ((X2 - X1 + 1) * 2, (Z2 - Z1 + 1) * 2), (30, 40, 70)); px = im.load()
    for k, f in info["isl"].items():
        for i in range(f.nx):
            for j in range(f.nz):
                if not f.inside[i, j]: continue
                x, z = f.x1 + i, f.z1 + j; h = int(f.ht[i, j]); c = max(40, min(255, 80 + (h - 170) * 3))
                col = (60, c, 70) if not f.pond[i, j] else (60, 100, 220)
                for a in (0, 1):
                    for b in (0, 1): px[(x - X1) * 2 + a, (z - Z1) * 2 + b] = col
    for (u, v), (a, b, n, cells) in info["bridges"].items():
        for t in range(n + 1):
            x = round(a[0] + (b[0] - a[0]) * t / max(1, n)); z = round(a[2] + (b[2] - a[2]) * t / max(1, n))
            if X1 <= x <= X2 and Z1 <= z <= Z2: px[(x - X1) * 2, (z - Z1) * 2] = (240, 200, 90)
    im.save(path)

if __name__ == "__main__":
    out = sys.argv[1]; prev = len(sys.argv) > 2
    os.makedirs(out, exist_ok=True)
    sc, info = build(out)
    bad = check(sc, info)
    nv, vbad = vine_check(sc); print("vines:", nv, "unsupported:", len(vbad), vbad[:6])
    if prev: preview_png(sc, info, os.path.join(out, "pandora_preview.png"))
    cmds = sc.save(out, "pan")
    open(os.path.join(out, "chests.txt"), "w").write("\n".join(f"{x} {y} {z} {t}" for (x, y, z, t) in CHESTS) + "\n")
    open(os.path.join(out, "post_place.txt"), "w").write("# water kicks: after all pieces are placed, with the island chunks loaded, for each line: setblock <cell> stone then setblock <cell> air (starts the waterfall flow)\n"
                                                         + "\n".join(f"{x} {y} {z}" for (x, y, z) in KICKS) + "\n")
    json.dump(dict(features=FEAT, signs=SIGNS, waterfalls=[{k: v for k, v in w.items()} for w in info["waterfalls"]], bulbs=len(info["bulbs"]), vines=info["vines"]), open(os.path.join(out, "features.json"), "w"), indent=1, default=list)
    print("walk/leak/clip failures:", bad, "| vines unsupported:", len(vbad), "| chests:", len(CHESTS), "| pieces:", len(cmds), "| bulbs:", len(info["bulbs"]), "| vine cells:", info["vines"])
