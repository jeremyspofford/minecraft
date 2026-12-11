#!/usr/bin/env python3
"""THE LABYRINTH - a large trapped maze east of Tarn End / Fairground (staged structure pack, NOT deployed).
Site: maze body x296..517 z-122..99 (222 x 222, 44 x 44 cells of 3-wide corridors, 2-thick walls, 5 high; outer ring 7 high), flat pad at y65 + blended border (terrain from the
live hmap survey tools/maze_hmap.json).  Gates: West (grand, on the East Road axis z-14), North, South; centre = Heart plaza (lava moat + vault + loot chests);
secret exit = hatch in the vault floor -> ladder -> 120 block tunnel -> one-way iron door -> stairs up to the Exit Hall east of the maze.
Traps (all at wrong turns / dead ends, see reports/maze_traps.md): snow-covered water pit, webbed spike pit, tripwire arrow gallery, guarded chest, closing gate + hidden lever,
fake exit door, cobweb thicket.  Every trap has a way out; the safe solution never touches a trigger (checked by BFS with all trigger columns walled off).
usage: maze_build.py <outdir> [--seed N]        -> <outdir>/structures/cw/maze_<i>_<j>.mcstructure, place_cmds.txt, prep_cmds.txt, post_cmds.txt, maze_map.png, maze_data.json
       maze_build.py <outdir> --yard             -> lab test yard (every trap module in every orientation) at x3000.. y100.. z3000.. (loaded in the LAB only)
Needs numpy/PIL only for the preview PNG (PYTHONPATH=tools/pylibs)."""
import os, sys, json, math, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scene as S

# ------------------------------------------------------------------------------------------------------------------------------ site constants
G = 65                                   # floor row (top surface of the corridor floor = G; feet level G+1)
X0, Z0 = 296, -122                       # NW corner of the maze body
N, PITCH = 44, 5
SIZE = N * PITCH + 2                     # 222
XE, ZE = X0 + SIZE - 1, Z0 + SIZE - 1    # 517, 99
BORDER, BLEND = 14, 18
HEART = (20, 23)                         # cell index range (both axes) of the heart block
HX1, HX2 = X0 + PITCH * HEART[0] + 2, X0 + PITCH * HEART[1] + 4       # 398..415
HZ1, HZ2 = Z0 + PITCH * HEART[0] + 2, Z0 + PITCH * HEART[1] + 4       # -20..-3
CX2, CZ2 = HX1 + HX2 + 1, HZ1 + HZ2 + 1                               # doubled centre (813, -23)  -> centre (406.5, -11.5)
SC = dict(x1=250, z1=-154, x2=549, z2=145, y0=G - 16, y1=G + 16)
TUN_Z = -11                              # tunnel centre row (3 wide: -12..-10)
TF = G - 7                               # tunnel floor row; interior rows G-6..G-3, ceiling row G-2
LOOT_FILL = 0.0

# ------------------------------------------------------------------------------------------------------------------------------ small helpers
def hsh(x, y, z, s=0):
    h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (s * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
def smooth(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def leaves(n): return f'{n} ["persistent_bit"=true,"update_bit"=false]'
def log(n, axis="y"): return f'{n} ["pillar_axis"="{axis}"]'
LANT = 'lantern ["hanging"=false]'; LANT_H = 'lantern ["hanging"=true]'; SLANT = 'soul_lantern ["hanging"=false]'
def stair(mat, asc, top=False): return f'{mat}_stairs ["weirdo_direction"={ {"E":0,"W":1,"S":2,"N":3}[asc] },"upside_down_bit"={"true" if top else "false"}]'
def card(vec): return {(1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[vec]
def fdir(vec): return {(0, -1): 2, (0, 1): 3, (-1, 0): 4, (1, 0): 5}[vec]             # dispenser / ladder / button facing_direction (2N 3S 4W 5E)
def pdir(vec): return {(0, 1): 2, (0, -1): 3, (1, 0): 4, (-1, 0): 5}[vec]             # PISTON facing_direction (lab-verified: 2=+z 3=-z 4=+x 5=-x)
def hook_dir(vec): return {(0, 1): 0, (-1, 0): 1, (0, -1): 2, (1, 0): 3}[vec]          # tripwire_hook direction = the way the hook faces (lab-verified)
def lever_dir(vec): return {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[vec]   # wall lever: the way it faces (away from its wall)
DISP = lambda vec: f'dispenser ["facing_direction"={fdir(vec)}]'
HOOK = lambda vec: f'tripwire_hook ["direction"={hook_dir(vec)},"attached_bit"=true,"powered_bit"=false]'
STRING = 'tripwire ["attached_bit"=true]'

# ------------------------------------------------------------------------------------------------------------------------------ natural height (live survey)
_H = None
def _load_h():
    global _H
    d = json.load(open(os.path.join(HERE, "maze_hmap.json"))); rows = d["h"]
    for _ in range(40):                                      # fill unsurveyed samples from neighbours
        ch = False
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                if v < -900:
                    for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                        if 0 <= a < len(rows) and 0 <= b < len(r) and rows[a][b] > -900: rows[i][j] = rows[a][b]; ch = True; break
        if not ch: break
    _H = (d["x1"], d["z1"], d["step"], rows)
def nat(x, z):
    if _H is None: _load_h()
    x1, z1, st, rows = _H
    fx, fz = (x - x1) / st, (z - z1) / st
    ix = max(0, min(len(rows) - 2, int(math.floor(fx)))); iz = max(0, min(len(rows[0]) - 2, int(math.floor(fz))))
    tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
    a, b, c, d = rows[ix][iz], rows[ix + 1][iz], rows[ix][iz + 1], rows[ix + 1][iz + 1]
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz

# ------------------------------------------------------------------------------------------------------------------------------ the maze (growing tree, heart block pre-opened)
DIRV = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}
class Maze:
    def __init__(self, seed=11, loops=14):
        rng = random.Random(seed); self.rng = rng
        self.heart = {(i, j) for i in range(HEART[0], HEART[1] + 1) for j in range(HEART[0], HEART[1] + 1)}
        self.adj = collections.defaultdict(set)
        def link(a, b): self.adj[a].add(b); self.adj[b].add(a)
        for a in self.heart:
            for d in ((1, 0), (0, 1)):
                b = (a[0] + d[0], a[1] + d[1])
                if b in self.heart: link(a, b)
        seen = set(self.heart); active = sorted(self.heart); rng.shuffle(active)
        while active:
            k = len(active) - 1 if rng.random() < 0.78 else rng.randrange(len(active))
            c = active[k]
            nb = [(c[0] + dx, c[1] + dy) for dx, dy in DIRV.values() if 0 <= c[0] + dx < N and 0 <= c[1] + dy < N and (c[0] + dx, c[1] + dy) not in seen]
            if not nb: del active[k]; continue
            n = rng.choice(nb); link(c, n); seen.add(n); active.append(n)
        self._dist()
        # entrances: West at row 21 (road axis), North / South = farthest boundary cell in their middle range
        self.gates = {"W": (0, 21)}
        self.gates["N"] = max(((i, 0) for i in range(24, 36)), key=lambda c: self.dist[c])
        self.gates["S"] = max(((i, N - 1) for i in range(8, 20)), key=lambda c: self.dist[c])
        self.sol = {}
        for g, c in self.gates.items(): self.sol[g] = self.path_to_heart(c)
        self.solset = set(c for p in self.sol.values() for c in p)
        # decoy loops: remove a wall between two cells at the same distance from the heart whose tree path is long (they only add detours, never shortcuts)
        cand = []
        for i in range(N):
            for j in range(N):
                for dx, dy in ((1, 0), (0, 1)):
                    a, b = (i, j), (i + dx, j + dy)
                    if b[0] >= N or b[1] >= N or b in self.adj[a] or a in self.heart or b in self.heart: continue
                    if abs(self.dist[a] - self.dist[b]) <= 1 and self.tree_len(a, b) >= 14: cand.append((a, b))
        rng.shuffle(cand); self.loops = []
        for a, b in cand:
            if len(self.loops) >= loops: break
            if a in self.solset or b in self.solset: continue
            if len(self.adj[a]) >= 3 or len(self.adj[b]) >= 3: continue
            if any(abs(a[0] - l[0][0]) + abs(a[1] - l[0][1]) < 6 for l in self.loops): continue
            self.adj[a].add(b); self.adj[b].add(a); self.loops.append((a, b))
        self._dist()
    def _dist(self):
        self.dist = {}; self.par = {}; q = collections.deque(self.heart)
        for c in self.heart: self.dist[c] = 0; self.par[c] = None
        while q:
            c = q.popleft()
            for n in self.adj[c]:
                if n not in self.dist: self.dist[n] = self.dist[c] + 1; self.par[n] = c; q.append(n)
    def path_to_heart(self, c):
        p = [c]
        while self.par[p[-1]] is not None: p.append(self.par[p[-1]])
        return p
    def tree_len(self, a, b):
        pa, pb = {}, {}
        x = a; k = 0
        while x is not None: pa[x] = k; k += 1; x = self.par_tree(x)
        x = b; k = 0
        while x is not None:
            if x in pa: return pa[x] + k
            k += 1; x = self.par_tree(x)
        return 999
    def par_tree(self, x):                                  # parent in the ORIGINAL spanning tree (before loops): recorded lazily
        return self.par.get(x)
    def deg(self, c): return len(self.adj[c])

# ------------------------------------------------------------------------------------------------------------------------------ geometry maps
def cell_x(i): return X0 + PITCH * i + 2
def cell_z(j): return Z0 + PITCH * j + 2
def cell_of(x, z):
    dx, dz = x - X0, z - Z0
    if not (0 <= dx < SIZE and 0 <= dz < SIZE): return None
    kx, rx = divmod(dx, PITCH); kz, rz = divmod(dz, PITCH)
    if kx < N and kz < N and rx >= 2 and rz >= 2: return (kx, kz)
    return None

def build_open(mz):
    O = [[False] * SIZE for _ in range(SIZE)]
    for i in range(N):
        for j in range(N):
            for a in range(3):
                for b in range(3): O[PITCH * i + 2 + a][PITCH * j + 2 + b] = True
    for a, nbs in mz.adj.items():
        for b in nbs:
            if b < a: continue
            (i, j), (i2, j2) = a, b
            if i2 == i + 1 and j2 == j:
                for x in (PITCH * i2, PITCH * i2 + 1):
                    for bb in range(3): O[x][PITCH * j + 2 + bb] = True
            elif j2 == j + 1 and i2 == i:
                for z in (PITCH * j2, PITCH * j2 + 1):
                    for bb in range(3): O[PITCH * i + 2 + bb][z] = True
    hx0, hx1 = PITCH * HEART[0] + 2, PITCH * HEART[1] + 4
    for x in range(hx0, hx1 + 1):
        for z in range(hx0, hx1 + 1): O[x][z] = True
    for g, (i, j) in mz.gates.items():                      # gate openings through the outer wall
        if g == "W": xs, zs = (0, 1), range(PITCH * j + 2, PITCH * j + 5)
        elif g == "N": xs, zs = range(PITCH * i + 2, PITCH * i + 5), (0, 1)
        else: xs, zs = range(PITCH * i + 2, PITCH * i + 5), (PITCH * N, PITCH * N + 1)
        for x in xs:
            for z in zs: O[x][z] = True
    return O

def zone(dx, dz):
    jx = 5 * math.sin(dz * 0.05) + 3 * math.sin(dz * 0.13 + 1); jz = 5 * math.sin(dx * 0.05 + 2) + 3 * math.sin(dx * 0.11)
    east, south = dx > SIZE / 2 + jx, dz > SIZE / 2 + jz
    if abs(dx - SIZE / 2) < 17 and abs(dz - SIZE / 2) < 17: return "temple"
    return ("garden", "ruins", "thorn", "crypt")[(1 if east else 0) + (2 if south else 0)]

def wall_block(zn, x, y, z):
    r = hsh(x, y, z)
    if zn == "garden": return leaves("oak_leaves" if r < 0.78 else "azalea_leaves" if r < 0.88 else "azalea_leaves_flowered" if r < 0.95 else "birch_leaves")
    if zn == "thorn": return leaves("dark_oak_leaves" if r < 0.66 else "spruce_leaves")
    if zn == "ruins": return "stone_bricks" if r < 0.5 else "mossy_stone_bricks" if r < 0.82 else "cracked_stone_bricks"
    if zn == "crypt": return "deepslate_bricks" if r < 0.5 else "cracked_deepslate_bricks" if r < 0.72 else "deepslate_tiles" if r < 0.92 else "polished_blackstone_bricks"
    return "mossy_stone_bricks" if r < 0.45 else "stone_bricks" if r < 0.8 else "chiseled_stone_bricks"
def post_block(zn):
    return {"garden": log("oak_log"), "thorn": log("dark_oak_log"), "ruins": "chiseled_stone_bricks", "crypt": "polished_deepslate", "temple": "chiseled_stone_bricks"}[zn]
def floor_block(zn, x, z):
    r = hsh(x, 0, z, 5)
    if zn == "garden": return "grass_block" if r < 0.8 else "grass_path"
    if zn == "thorn": return "podzol" if r < 0.55 else "coarse_dirt" if r < 0.85 else "grass_block"
    if zn == "ruins": return "mossy_cobblestone" if r < 0.4 else "cobblestone" if r < 0.8 else "gravel"
    if zn == "crypt": return "polished_deepslate" if r < 0.45 else "cobbled_deepslate" if r < 0.85 else "polished_blackstone"
    return "stone_bricks" if r < 0.5 else "mossy_stone_bricks"
def under_block(zn): return "dirt" if zn in ("garden", "thorn") else "stone"

# ------------------------------------------------------------------------------------------------------------------------------ Scene builder
class Frame:
    """local frame of a trap: u = travel direction d (into the dead end), v = to the right (world: vd = (-dz, dx)); y is absolute."""
    def __init__(self, sc, ox, oz, d):
        self.sc, self.ox, self.oz, self.d = sc, ox, oz, d; self.vd = (-d[1], d[0])
    def w(self, u, v): return (self.ox + u * self.d[0] + v * self.vd[0], self.oz + u * self.d[1] + v * self.vd[1])
    def vec(self, du, dv): return (du * self.d[0] + dv * self.vd[0], du * self.d[1] + dv * self.vd[1])
    def set(self, u, v, y, b): x, z = self.w(u, v); self.sc.set(x, y, z, b)
    def get(self, u, v, y): x, z = self.w(u, v); return self.sc.get(x, y, z)
    def fill(self, u1, v1, u2, v2, y1, y2, b):
        xa, za = self.w(u1, v1); xb, zb = self.w(u2, v2); self.sc.fill(xa, y1, za, xb, y2, zb, b)
    def pos(self, u, v, y): x, z = self.w(u, v); return (x, y, z)
def frame_for(F, d, cell_w=None):
    """frame whose (u=0..2, v=0..2) covers the interior of cell F (i,j) when travelling in direction d"""
    fx0, fz0 = cell_x(F[0]), cell_z(F[1])
    if d == (1, 0): o = (fx0, fz0)
    elif d == (-1, 0): o = (fx0 + 2, fz0 + 2)
    elif d == (0, 1): o = (fx0 + 2, fz0)
    else: o = (fx0, fz0 + 2)
    return o

class Log:                                    # everything the post-placement files need
    def __init__(self): self.disp = []; self.chests = []; self.signs = []; self.traps = []; self.trig_cols = set(); self.notes = []

def _occ():
    try: return set(map(tuple, json.load(open(os.path.join(HERE, "occupied_cols.json")))))
    except Exception: return set()
def terrain(sc):
    occ = _occ(); R = BORDER + BLEND; x1, x2, z1, z2 = X0 - R, XE + R, Z0 - R, ZE + R; vol = [0, 0]; wet = 0
    for x in range(max(x1, SC["x1"]), min(x2, SC["x2"]) + 1):
        for z in range(max(z1, SC["z1"]), min(z2, SC["z2"]) + 1):
            dx = max(X0 - BORDER - x, 0, x - (XE + BORDER)); dz = max(Z0 - BORDER - z, 0, z - (ZE + BORDER)); d = math.hypot(dx, dz)
            n = nat(x, z); ne = max(n, 62.0)
            h = G if d <= 0 else int(round(G * (1 - smooth(d / BLEND)) + ne * smooth(d / BLEND)))
            if d >= BLEND or (x, z) in occ: continue                             # natural terrain untouched beyond the blend / never touch settlement columns
            inside = X0 - BORDER <= x <= XE + BORDER and Z0 - BORDER <= z <= ZE + BORDER
            yb = SC["y0"] if inside else max(SC["y0"], int(min(h, n)) - 5)
            sc.fill(x, yb, z, x, h - 4, z, "stone"); sc.fill(x, h - 3, z, x, h - 1, z, "dirt"); sc.set(x, h, z, "grass_block")
            if h > n: vol[0] += h - int(n)
            if h < n: vol[1] += int(n) - h
            if n < 62: wet += 1
    return dict(fill=vol[0], cut=vol[1], wet_cols=wet)

def sconce(sc, x, z):
    zn = zone(x - X0, z - Z0)
    if zn in ("garden", "thorn"): sc.set(x, G + 3, z, "shroomlight")                      # glow-fruit in the hedge
    else: sc.set(x, G + 2, z, "stone_bricks"); sc.set(x, G + 3, z, SLANT if zn == "crypt" else LANT)        # lantern on a shelf in a wall niche

def ensure_light(sc, mz, O, lg, thresh=5):
    """block-light model: every sconce / sea lantern lights the open cells around it (-1 per step, source 2 blocks above the feet); add sconces until every 3x3 cell has light >= thresh everywhere"""
    L = {}
    def spread(seeds):
        q = collections.deque()
        for k, lv in seeds:
            if L.get(k, -1) < lv: L[k] = lv; q.append(k)
        while q:
            k = q.popleft(); lv = L[k] - 1
            if lv <= 0: continue
            for ax, az in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (k[0] + ax, k[1] + az)
                if 0 <= n[0] < SIZE and 0 <= n[1] < SIZE and O[n[0]][n[1]] and L.get(n, -1) < lv: L[n] = lv; q.append(n)
    seeds = []
    for dx in range(SIZE):
        for dz in range(SIZE):
            x, z = X0 + dx, Z0 + dz
            if O[dx][dz]:
                if sc.get(x, G, z).endswith("sea_lantern"): seeds.append(((dx, dz), 14))
            else:
                n = sc.get(x, G + 3, z)
                if "lantern" in n or "shroomlight" in n:
                    for ax, az in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        if 0 <= dx + ax < SIZE and 0 <= dz + az < SIZE and O[dx + ax][dz + az]: seeds.append(((dx + ax, dz + az), 12))
    spread(seeds); dark0 = 0; added = 0
    for i in range(N):
        for j in range(N):
            tiles = [(PITCH * i + 2 + a, PITCH * j + 2 + b) for a in range(3) for b in range(3)]
            if min(L.get(t, 0) for t in tiles) >= thresh: continue
            dark0 += 1
            for k in sorted(range(4), key=lambda k: hsh(i, j, k, 11)):
                dxs, dzs = ((0, -1), (1, 0), (0, 1), (-1, 0))[k]
                wx, wz = PITCH * i + 3 + 2 * dxs, PITCH * j + 3 + 2 * dzs
                if O[wx][wz]: continue
                sconce(sc, X0 + wx, Z0 + wz); spread([((wx - dxs, wz - dzs), 12)]); added += 1; break
    tiles_dark = sum(1 for dx in range(SIZE) for dz in range(SIZE) if O[dx][dz] and L.get((dx, dz), 0) < thresh and not (HX1 <= X0 + dx <= HX2 and HZ1 <= Z0 + dz <= HZ2))
    lg.light = dict(cells_below_threshold_before=dark0, sconces_added=added, open_tiles_below_threshold_after=tiles_dark, threshold=thresh)

def build_maze(sc, mz, O, lg):
    for dx in range(SIZE):
        for dz in range(SIZE):
            x, z = X0 + dx, Z0 + dz; zn = zone(dx, dz)
            kx, rx = divmod(dx, PITCH); kz, rz = divmod(dz, PITCH)
            outer = kx == 0 or kx == N or kz == 0 or kz == N
            if O[dx][dz]:
                sc.fill(x, G - 3, z, x, G - 1, z, under_block(zn)); sc.set(x, G, z, floor_block(zn, x, z)); continue
            sc.fill(x, G - 3, z, x, G - 1, z, under_block(zn)); sc.set(x, G, z, "dirt")
            post = rx < 2 and rz < 2 and not (kx in (0, N) and kz in (0, N) and False)
            top = G + 7 if (outer and (kx in (0, N) and rz >= 0 or kz in (0, N))) else G + 5
            if outer:
                for y in range(G + 1, G + 8):
                    r = hsh(x, y, z, 3); sc.set(x, y, z, "stone_bricks" if r < 0.5 else "mossy_stone_bricks" if r < 0.8 else "cracked_stone_bricks")
                if (x + z) % 2 == 0: sc.set(x, G + 8, z, "stone_bricks")
                if post and rx == 0 and rz == 0 and (kx + kz) % 2 == 0: sc.set(x, G + 8, z, "chiseled_stone_bricks")
            elif post:
                for y in range(G + 1, G + 6): sc.set(x, y, z, post_block(zn))
            else:
                for y in range(G + 1, G + 6): sc.set(x, y, z, wall_block(zn, x, y, z))
    # post lanterns, sconces
    for kx in range(1, N):
        for kz in range(1, N):
            x, z = X0 + PITCH * kx, Z0 + PITCH * kz
            if O[x - X0][z - Z0]: continue
            zn = zone(x - X0, z - Z0)
            if (kx + kz) % 4 == 0:
                sc.set(x, G + 6, z, "nether_brick_fence" if zn == "crypt" else "dark_oak_fence" if zn == "thorn" else "oak_fence"); sc.set(x, G + 7, z, SLANT if zn == "crypt" else LANT)
    for i in range(N):
        for j in range(N):
            if (i, j) in mz.heart: continue
            for k, (dx, dz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                if hsh(i, j, k, 9) > 0.12: continue
                cx, cz = cell_x(i) + 1 + 2 * dx, cell_z(j) + 1 + 2 * dz                   # inner wall row, centre of that side
                if O[cx - X0][cz - Z0]: continue
                sconce(sc, cx, cz)

def cdx(x): return abs(2 * x - (HX1 + HX2)) // 2          # cell distance from the plaza centre columns (0 = the two centre columns x406,407)
def cdz(z): return abs(2 * z - (HZ1 + HZ2)) // 2
def build_heart(sc, mz, lg):
    """plaza floor with glowing strips, vault (8x8, 4 doors, 6x6 inside), 2-wide lava moat with 4 stone bridges, pillars, loot chests; the hatch/ladder shaft is added by build_shaft()"""
    for x in range(HX1, HX2 + 1):
        for z in range(HZ1, HZ2 + 1):
            c = max(cdx(x), cdz(z)); mx, mz_ = cdx(x) == 0, cdz(z) == 0
            sc.fill(x, G - 3, z, x, G - 1, z, "stone"); r = hsh(x, 1, z, 7)
            sc.set(x, G, z, "polished_andesite" if (x + z) % 2 else "stone_bricks" if r < 0.7 else "mossy_stone_bricks")
            for y in range(G + 1, G + 9): sc.set(x, y, z, "air")
            if (mx or mz_) and c >= 6: sc.set(x, G, z, "sea_lantern")                       # glowing strips from the four plaza edges
            if cdx(x) == cdz(z) and c >= 6: sc.set(x, G, z, "sea_lantern")                  # and along the diagonals
            if 4 <= c <= 5:                                                                  # moat (2 wide) with four bridges
                if (mx and cdz(z) >= 4) or (mz_ and cdx(x) >= 4): sc.set(x, G, z, "stone_bricks"); continue
                sc.set(x, G - 2, z, "polished_blackstone"); sc.fill(x, G - 1, z, x, G, z, "lava")
            elif c == 3:                                                                     # vault wall, 2-wide doors on every side
                door = (mx and cdz(z) == 3) or (mz_ and cdx(x) == 3)
                for y in range(G + 1, G + 6):
                    if door and y <= G + 3: continue
                    sc.set(x, y, z, "chiseled_stone_bricks" if y in (G + 1, G + 5) else "polished_blackstone_bricks" if (x + z) % 3 else "cracked_polished_blackstone_bricks")
                if door: sc.set(x, G, z, "gold_block")
            elif c <= 2:                                                                     # vault interior 6x6
                sc.set(x, G, z, "polished_blackstone" if (x + z) % 2 else "gilded_blackstone")
                if c == 2 and (x + z) % 3 == 0: sc.set(x, G, z, "sea_lantern")
            if c <= 3: sc.set(x, G + 6, z, "polished_blackstone_bricks")                      # vault roof ...
    for x in (406, 407):
        for z in (-12, -11): sc.set(x, G + 6, z, "glass")                                  # ... with a skylight over the pedestal
    for x in (406, 407):
        for z in (-12, -11): sc.set(x, G, z, "gold_block")
    sc.set(406, G + 1, -12, "emerald_block"); sc.set(406, G + 2, -12, LANT)
    sc.set(406, G + 1, -11, 'end_rod ["facing_direction"=1]'); sc.set(407, G + 1, -12, 'end_rod ["facing_direction"=1]')
    for (px, pz) in ((HX1 + 1, HZ1 + 1), (HX2 - 1, HZ1 + 1), (HX1 + 1, HZ2 - 1), (HX2 - 1, HZ2 - 1)):
        for y in range(G + 1, G + 7): sc.set(px, y, pz, "chiseled_stone_bricks" if y % 3 == 0 else "stone_bricks")
        sc.set(px, G + 7, pz, "oak_fence"); sc.set(px, G + 8, pz, LANT)
    tables = ["chests/simple_dungeon", "chests/desert_pyramid", "chests/jungle_temple", "chests/stronghold_library", "chests/woodland_mansion", "chests/end_city_treasure"]
    for k, (x, z, f) in enumerate(((404, -14, "south"), (409, -14, "south"), (404, -9, "north"), (409, -9, "north"), (404, -11, "east"), (409, -11, "west"))):
        sc.set(x, G + 1, z, f'chest ["minecraft:cardinal_direction"="{f}"]'); lg.chests.append((x, G + 1, z, tables[k]))
    lg.heart = dict(centre=(406, G + 1, -12), hatch=(407, G, -11))

def build_shaft(sc, lg):
    """hatch in the pedestal corner (407,-11) + ladder shaft down into the first tunnel column; ladder faces east (attached to the solid block at x=406)"""
    for y in range(TF + 1, G): sc.set(407, y, TUN_Z, "air")
    for y in range(TF + 1, G): sc.set(407, y, TUN_Z, f'ladder ["facing_direction"=5]')
    sc.set(407, G, TUN_Z, 'trapdoor ["direction"=0,"open_bit"=false,"upside_down_bit"=true]')

def build_tunnel(sc, lg):
    x0, x1 = 407, XE + 4
    for x in range(x0, x1 + 1):
        for z in range(TUN_Z - 1, TUN_Z + 2):
            sc.set(x, TF, z, "stone_bricks" if (x + z) % 4 else "polished_andesite")
            for y in range(TF + 1, TF + 5): sc.set(x, y, z, "air")
            sc.set(x, TF + 5, z, "stone_bricks")
        for z in (TUN_Z - 2, TUN_Z + 2):
            for y in range(TF, TF + 6): sc.set(x, y, z, "stone_bricks" if hsh(x, y, z, 1) < 0.7 else "mossy_stone_bricks")
        if (x - x0) % 8 == 4: sc.set(x, TF + 4, TUN_Z, LANT_H)
        if (x - x0) % 16 == 0 and x > x0 + 4:
            for z in (TUN_Z - 1, TUN_Z + 1): sc.set(x, TF, z, "sea_lantern")
    # ladder landing: the shaft column (407,-11) is part of the tunnel's first cell; bottom stone
    # exit: choke with a one-way iron door at x = XE+3 (opens from the tunnel side with the wooden button on the frame)
    xd = XE + 3
    for z in (TUN_Z - 1, TUN_Z + 1):
        for y in range(TF + 1, TF + 5): sc.set(xd, y, z, "stone_bricks")
    for y in (TF + 1, TF + 2):
        sc.set(xd, y, TUN_Z, f'iron_door ["direction"=0,"door_hinge_bit"=false,"open_bit"=false,"upper_block_bit"={"true" if y == TF + 2 else "false"}]')
    for y in (TF + 3, TF + 4): sc.set(xd, y, TUN_Z, "stone_bricks")
    sc.set(xd - 1, TF + 1, TUN_Z - 1, 'wooden_button ["facing_direction"=4,"button_pressed_bit"=false]')          # on the west face of the frame block (xd, TUN_Z-1)
    sc.set(xd - 1, TF + 1, TUN_Z + 1, 'wooden_button ["facing_direction"=4,"button_pressed_bit"=false]')
    # stairs up (+x) from x = XE+4 (row TF+1) to x = XE+10 (row G), 3 wide; cells above them open
    for k in range(7):
        x = XE + 4 + k
        for z in range(TUN_Z - 1, TUN_Z + 2):
            sc.fill(x, TF + 1 + k + 1, z, x, G + 4, z, "air"); sc.fill(x, TF, z, x, TF + k, z, "stone_bricks"); sc.set(x, TF + 1 + k, z, stair("stone_brick", "E"))
    for x in range(XE + 4, XE + 11):
        for z in (TUN_Z - 2, TUN_Z + 2): sc.fill(x, TF, z, x, G, z, "stone_bricks")
    lg.tunnel = dict(x0=x0, x1=XE + 10, z=TUN_Z, door=(xd, TF + 1, TUN_Z), top=(XE + 10, G + 1, TUN_Z))

def build_exit_hall(sc, lg):
    x1, x2, z1, z2 = XE + 3, XE + 13, TUN_Z - 5, TUN_Z + 5          # hall 11 x 11 (inside the flat pad x<=XE+14)
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if XE + 4 <= x <= XE + 10 and abs(z - TUN_Z) <= 1:                         # the stair trench from the tunnel stays open (stairs end at row G)
                for y in range(G + 1, G + 8): sc.set(x, y, z, "air")
                continue
            sc.set(x, G, z, "polished_andesite" if (x + z) % 2 else "stone_bricks")
            for y in range(G + 1, G + 8): sc.set(x, y, z, "air")
    for x in range(x1, x2 + 1):
        for z in (z1, z2):
            for y in range(G + 1, G + 6): sc.set(x, y, z, "stone_bricks" if y != G + 3 or (x - x1) % 3 else "iron_bars")
    for z in range(z1, z2 + 1):
        for x in (x1, x2):
            door = x == x2 and abs(z - TUN_Z) <= 1
            for y in range(G + 1, G + 6):
                if door and y <= G + 3: continue
                sc.set(x, y, z, "stone_bricks" if y != G + 3 or (z - z1) % 3 else "iron_bars")
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1): sc.set(x, G + 6, z, "stone_bricks" if (x + z) % 5 else "sea_lantern")
    for (x, z) in ((x1 + 2, z1 + 1), (x1 + 2, z2 - 1), (x2 - 2, z1 + 1), (x2 - 2, z2 - 1)): sc.set(x, G + 5, z, LANT_H)
    lg.exit_hall = dict(door=(x2, G + 1, TUN_Z), inside=(XE + 11, G + 1, TUN_Z + 3))

def build_gates(sc, mz, O, lg):
    # West grand gate: two 5x5 towers outside the wall flanking the opening, arch, portcullis bars
    jz = cell_z(mz.gates["W"][1])
    for (za, zb) in ((jz - 5, jz - 1), (jz + 3, jz + 7)):
        for x in range(X0 - 6, X0):
            for z in range(za, zb + 1):
                for y in range(G + 1, G + 12): sc.set(x, y, z, "stone_bricks" if hsh(x, y, z, 2) < 0.6 else "mossy_stone_bricks")
                if (x + z) % 2 == 0: sc.set(x, G + 12, z, "stone_bricks")
        for (x, z) in ((X0 - 6, za), (X0 - 6, zb), (X0 - 1, za), (X0 - 1, zb)):
            sc.set(x, G + 12, z, "chiseled_stone_bricks"); sc.set(x, G + 13, z, "oak_fence"); sc.set(x, G + 14, z, LANT)
    for x in range(X0 - 6, X0 + 2):
        for z in range(jz, jz + 3):
            for y in range(G + 5, G + 8): sc.set(x, y, z, "stone_bricks" if y != G + 6 else "chiseled_stone_bricks")
    for x in (X0 - 6,):
        for z in range(jz, jz + 3):
            for y in (G + 4,): sc.set(x, y, z, "iron_bars")
    for z in range(jz, jz + 3): sc.set(X0 - 3, G + 4, z, LANT_H)
    # North and South gates: pillars + lintel + lanterns
    for g in ("N", "S"):
        i, j = mz.gates[g]; xa = cell_x(i)
        zz = Z0 - 1 if g == "N" else ZE + 1; d = -1 if g == "N" else 1
        for dz in (0, 1, 2):
            for dx in (-2, 4):
                for y in range(G + 1, G + 10): sc.set(xa + dx + (0 if dx < 0 else 0), y, zz + d * dz, "stone_bricks" if y % 4 else "chiseled_stone_bricks")
            for dx in range(-2, 5):
                for y in range(G + 5, G + 7): sc.set(xa + dx, y, zz + d * dz, "stone_bricks")
        for dx in (-2, 4): sc.set(xa + dx, G + 10, zz, "oak_fence"); sc.set(xa + dx, G + 11, zz, LANT)
        for dx in (0, 2): sc.set(xa + dx, G + 4, zz + d, LANT_H)
    # ring path + lantern posts around the outer wall (distance 2..4), flat pad is already grass at G
    for t in range(-4, SIZE + 4):
        for k in (-4, -3, -2):
            for (x, z) in ((X0 + t, Z0 + k), (X0 + t, ZE - k), (X0 + k, Z0 + t), (XE - k, Z0 + t)):
                if XE + 3 <= x <= XE + 15 and TUN_Z - 6 <= z <= TUN_Z + 6: continue
                if abs(z - (jz + 1)) <= 8 and x < X0: continue
                sc.set(x, G, z, "grass_path" if hsh(x, 0, z, 4) < 0.85 else "gravel")
    for t in range(0, SIZE, 14):
        for (x, z) in ((X0 + t, Z0 - 5), (X0 + t, ZE + 5), (X0 - 5, Z0 + t), (XE + 5, Z0 + t)):
            if XE + 3 <= x <= XE + 15 and TUN_Z - 6 <= z <= TUN_Z + 6: continue
            sc.set(x, G + 1, z, "oak_fence"); sc.set(x, G + 2, z, LANT)

def build_road(sc, lg):
    """3-wide gravel / path road from x=266 (first free column east of the Fairground / Tarn End lots, which occupy x<=264) to the west gate, lantern posts, one stair step 64 -> 65"""
    xs, xe, zc = 266, X0 - 7, -14
    prof = lambda x: 64 if x < 281 else 65
    for x in range(xs, xe + 1):
        py = prof(x)
        if x >= X0 - BORDER:                                              # inside the flat pad: only the gravel strip
            for dz in (-1, 0, 1): sc.set(x, G, zc + dz, "grass_path" if hsh(x, 0, zc + dz, 6) < 0.8 else "gravel")
            continue
        for dz in range(-5, 6):
            z = zc + dz; a = abs(dz)
            top = py if a <= 2 else max(int(nat(x, z)) if nat(x, z) >= py - 3 else py - (a - 2), py - (a - 2))
            n = int(nat(x, z))
            sc.fill(x, min(top, n) - 3, z, x, top - 1, z, "dirt"); sc.fill(x, top + 1, z, x, top + 4, z, "air")
            if a <= 1: sc.set(x, top, z, "grass_path" if hsh(x, 0, z, 6) < 0.8 else "gravel")
            else: sc.set(x, top, z, "grass_block")
        if x == 281:
            for dz in (-1, 0, 1): sc.set(x, 64, zc + dz, stair("stone_brick", "E"))
        if (x - xs) % 12 == 6:
            for dz in (-3, 3):
                sc.set(x, py + 1, zc + dz, "oak_fence"); sc.set(x, py + 2, zc + dz, LANT)

# ------------------------------------------------------------------------------------------------------------------------------ trap modules  (local frame: u forward into the dead end, v right; see header)
# layout in u:  P cell -5..-3 | passage -2..-1 | F cell 0..2 | passage 3..4 | E cell 5..7 | far wall 8..9 ; v: walls -2,-1 | corridor 0..2 | walls 3,4
def solid_wall(fr, u, v, y, b="stone_bricks"): fr.set(u, v, y, b)

def mod_pit(fr, lg, kind):
    deep = 4 if kind == "snow" else 5; yb = G - deep
    fr.fill(0, 0, 2, 2, yb, G - 1, "air"); fr.fill(-1, 0, -1, 0, yb, G - 1, "air")
    fr.fill(0, 0, 2, 2, yb, yb, "stone_bricks" if kind == "snow" else "dripstone_block"); fr.set(-1, 0, yb, "stone_bricks")
    if kind == "snow":
        fr.fill(0, 0, 2, 2, yb + 1, yb + 2, "water"); fr.fill(-1, 0, -1, 0, yb + 1, yb + 2, "water")
        for u in range(3):
            for v in range(3): fr.set(u, v, G, "powder_snow")
        for u in range(3):
            for v in range(3): fr.set(u, v, G + 1, "air")
    else:                                                      # spike pit: same hidden powder-snow cap (cobweb caps hold an entity up for ever - lab-found), stalagmites on a dripstone floor, fall 5
        for u in range(3):
            for v in range(3):
                if (u + v) % 2 == 0: fr.set(u, v, yb + 1, 'pointed_dripstone ["hanging"=false,"dripstone_thickness"="tip"]')
                fr.set(u, v, G, "powder_snow"); fr.set(u, v, G + 1, "air")
    for y in range(yb + 1, G): fr.set(-1, 0, y, f'ladder ["facing_direction"={fdir(fr.vec(0, 1))}]')                # attached to the wall column at v=-1
    fr.set(-1, 0, G, 'trapdoor ["direction"=0,"open_bit"=false,"upside_down_bit"=true]')
    for u in range(0, 3):
        for v in range(0, 3): lg.trig_cols.add(fr.w(u, v))
    lg.trig_cols.add(fr.w(-1, 0))
    return dict(cols=[fr.w(u, v) for u in range(0, 3) for v in range(0, 3)], exit=fr.pos(-1, 0, G + 1), bottom=fr.pos(1, 1, yb + 1), shaft=[fr.pos(-1, 0, y) for y in range(yb + 1, G + 1)])

def mod_arrow(fr, lg, u=1):
    fr.set(u, -1, G + 1, HOOK(fr.vec(0, 1))); fr.set(u, 3, G + 1, HOOK(fr.vec(0, -1)))
    for v in range(3): fr.set(u, v, G + 1, STRING); fr.set(u, v, G + 2, "air")
    for (vw, vs, f) in ((-2, -1, (0, 1)), (4, 3, (0, -1))):
        fr.set(u, vw, G + 1, "stone_bricks"); fr.set(u, vw, G + 2, DISP(fr.vec(*f))); fr.set(u, vs, G + 2, "air")
        lg.disp.append(fr.pos(u, vw, G + 2))
    for v in range(3): lg.trig_cols.add(fr.w(u, v))
    return dict(cols=[fr.w(u, v) for v in range(3)])

def mod_cobweb(fr, lg):
    for u in range(3):
        for v in range(3): fr.set(u, v, G + 1, "web"); fr.set(u, v, G + 2, "web")
    for u in range(5, 8):
        for v in range(3):
            if hsh(*fr.w(u, v), 3, 8) < 0.45: fr.set(u, v, G + 1, "web")
    for u in range(3):
        for v in range(3): lg.trig_cols.add(fr.w(u, v))
    return dict(cols=[fr.w(u, v) for u in range(3) for v in range(3)])

def mod_fake_exit(fr, lg):
    dd = 0 if fr.d[0] != 0 else 1
    for y in (G + 1, G + 2): fr.set(8, 0, y, f'iron_door ["direction"={dd},"door_hinge_bit"=false,"open_bit"=false,"upper_block_bit"={"true" if y == G + 2 else "false"}]')
    fr.set(8, 1, G + 2, "stone_bricks"); fr.set(7, 1, G + 2, f'stone_button ["facing_direction"={fdir(fr.vec(-1, 0))},"button_pressed_bit"=false]')
    fr.set(8, 1, G + 1, DISP(fr.vec(-1, 0))); lg.disp.append(fr.pos(8, 1, G + 1))
    fr.set(8, 2, G + 1, "stone_bricks"); fr.set(8, 2, G + 2, "stone_bricks")
    for v in range(3): lg.trig_cols.add(fr.w(7, v))
    return dict(cols=[fr.w(7, v) for v in range(3)], door=fr.pos(8, 0, G + 1), button=fr.pos(7, 1, G + 2))

def mod_gate(fr, lg):
    dd = 0 if fr.d[0] != 0 else 1
    # choke (u 1..3): walls at v=0 and v=2, lintel over the tunnel at v=1, iron door at u=2 (open at rest = powered by the torch under the floor block)
    for u in (1, 2, 3):
        for y in range(G + 1, G + 6):
            fr.set(u, 0, y, "stone_bricks"); fr.set(u, 2, y, "stone_bricks")
            fr.set(u, 1, y, "stone_bricks" if y >= G + 3 else "air")
    for y in (G + 1, G + 2): fr.set(2, 1, y, f'iron_door ["direction"={dd},"door_hinge_bit"=false,"open_bit"=true,"upper_block_bit"={"true" if y == G + 2 else "false"}]')
    fr.set(2, 1, G, "stone_bricks"); fr.set(2, 1, G - 1, 'redstone_torch ["torch_facing_direction"="top"]'); fr.set(2, 1, G - 2, "stone")
    # tripwire across u=4 (hooks in the wall inner rows), left hook powers block W_L above the piston Pst1 in the floor row of the outer wall row
    fr.set(4, -1, G + 1, HOOK(fr.vec(0, 1))); fr.set(4, 3, G + 1, HOOK(fr.vec(0, -1)))
    for v in range(3): fr.set(4, v, G + 1, STRING); fr.set(4, v, G + 2, "air")
    fr.set(4, -2, G + 1, "stone_bricks"); fr.set(4, 4, G + 1, "stone_bricks")
    fr.set(4, -2, G, f'piston ["facing_direction"={pdir(fr.vec(1, 0))}]')                # Pst1 pushes +u
    fr.set(5, -2, G, "redstone_block"); fr.set(6, -2, G, "air")                          # RB at rest in P1, pocket P2
    fr.set(7, -2, G, f'piston ["facing_direction"={pdir(fr.vec(-1, 0))}]')               # Pst2 pushes -u (reset)
    fr.set(7, -2, G + 1, "stone_bricks"); fr.set(7, -1, G + 1, f'lever ["lever_direction"="{lever_dir(fr.vec(0, 1))}","open_bit"=false]')   # reset lever in a wall niche
    fr.set(6, -2, G - 1, "redstone_wire"); fr.set(5, -2, G - 1, "air"); fr.set(7, -2, G - 1, "air")   # output dust under P2, diagonal down to y=G-2 (the air pocket at u=7 stops the dust from powering the block under Pst2 = spurious reset, lab-found)
    for u in (5, 4, 3, 2): fr.set(u, -2, G - 2, "redstone_wire")
    fr.set(2, -1, G - 2, "redstone_wire"); fr.set(2, 0, G - 2, "redstone_wire")          # -> block B2 under the door column
    for v in range(3): lg.trig_cols.add(fr.w(4, v))
    lg.trig_cols.update(fr.w(u, v) for u in (1, 2, 3) for v in (0, 1, 2))
    return dict(cols=[fr.w(4, v) for v in range(3)], lever=fr.pos(7, -1, G + 1), door=fr.pos(2, 1, G + 1))

def bait_chest(fr, lg, table, u=7, v=1):
    fr.set(u, v, G + 1, f'chest ["minecraft:cardinal_direction"="{ {"N":"north","S":"south","E":"east","W":"west"}[card(fr.vec(-1, 0))] }"]')
    lg.chests.append(fr.pos(u, v, G + 1) + (table,))

# ------------------------------------------------------------------------------------------------------------------------------ trap placement on the maze
def tails(mz, O):
    """dead ends with a straight tail P-F-E (all three collinear) -> list of dicts"""
    res = []
    for E, nbs in mz.adj.items():
        if len(nbs) != 1 or E in mz.heart or E in mz.gates.values(): continue
        F = next(iter(nbs)); d = (E[0] - F[0], E[1] - F[1])
        if len(mz.adj[F]) != 2: continue
        P = next(c for c in mz.adj[F] if c != E)
        if (F[0] - P[0], F[1] - P[1]) != d: continue
        # branch back to the first junction
        br = [E, F, P]; cur = P; prev = F
        while len(mz.adj[cur]) == 2 and cur not in mz.solset:
            nx = next(c for c in mz.adj[cur] if c != prev); br.append(nx); prev, cur = cur, nx
        res.append(dict(E=E, F=F, P=P, d=d, branch=br, junction=br[-1], length=len(br)))
    return res

KINDS = ["snow", "arrow", "gate", "spike", "guard", "fake", "snow", "web", "arrow", "snow", "spike", "guard", "fake", "arrow", "snow", "gate", "web", "spike", "guard", "snow", "arrow", "fake", "snow", "spike", "arrow", "web", "guard", "snow", "fake", "arrow"]
def place_traps(sc, mz, O, lg, want=30):
    ts = tails(mz, O); rng = random.Random(5)
    def ok(t):
        for c in t["branch"][:4]:
            if c in mz.heart or (c[0] >= 19 and HEART[0] <= c[1] <= HEART[1]): return False          # keep the tunnel band east of the heart free
        E = t["E"]
        if min(abs(E[0] - g[0]) + abs(E[1] - g[1]) for g in mz.gates.values()) < 5: return False
        return t["length"] >= 3
    ts = [t for t in ts if ok(t)]; ts.sort(key=lambda t: -t["length"] - rng.random() * 3)
    chosen = []
    for t in ts:
        if any(abs(t["E"][0] - c["E"][0]) + abs(t["E"][1] - c["E"][1]) < 7 for c in chosen): continue
        chosen.append(t)
        if len(chosen) >= want: break
    tables = ["chests/simple_dungeon", "chests/desert_pyramid", "chests/jungle_temple", "chests/abandoned_mineshaft", "chests/stronghold_corridor", "chests/pillager_outpost"]
    out = []
    for k, t in enumerate(chosen):
        kind = KINDS[k % len(KINDS)]; d = t["d"]; o = frame_for(t["F"], d); fr = Frame(sc, o[0], o[1], d); nd0, nc0 = len(lg.disp), len(lg.chests)
        info = dict(kind=kind, id=k + 1, F=t["F"], E=t["E"], d=d, branch_len=t["length"], junction=t["junction"], branch_cells=t["branch"])
        if kind in ("snow", "spike"): info.update(mod_pit(fr, lg, kind)); bait_chest(fr, lg, tables[k % len(tables)])
        elif kind == "arrow": info.update(mod_arrow(fr, lg))
        elif kind == "guard": info.update(mod_arrow(fr, lg)); bait_chest(fr, lg, tables[k % len(tables)])
        elif kind == "gate": info.update(mod_gate(fr, lg)); bait_chest(fr, lg, tables[k % len(tables)])
        elif kind == "web": info.update(mod_cobweb(fr, lg))
        elif kind == "fake": info.update(mod_fake_exit(fr, lg))
        info["frame"] = (o[0], o[1], d); info["disp"] = lg.disp[nd0:]; info["chest"] = lg.chests[nc0:]
        lg.traps.append(info); out.append(info)
    return out

# ------------------------------------------------------------------------------------------------------------------------------ build + checks + outputs
def make_scene(seed=11):
    sc = S.Scene(SC["x1"], SC["z1"], SC["x2"], SC["z2"], SC["y0"], SC["y1"]); lg = Log()
    mz = Maze(seed); O = build_open(mz)
    lg.terrain = terrain(sc); build_maze(sc, mz, O, lg); ensure_light(sc, mz, O, lg); build_gates(sc, mz, O, lg); build_heart(sc, mz, lg); build_tunnel(sc, lg); build_shaft(sc, lg); build_exit_hall(sc, lg); build_road(sc, lg)
    place_traps(sc, mz, O, lg)
    return sc, mz, O, lg


# ------------------------------------------------------------------------------------------------------------------------------ offline verification (BFS)
def _op(n): return (S.is_open(n) or n.endswith("trapdoor")) and "lava" not in n          # lava is never walkable
class Walk2(S.Walk):
    """scene.Walk + ladders + wooden hatches (a feet cell in a trapdoor with a ladder below is standable)"""
    def stand(self, x, y, z):
        n0, n1, nb = self.name(x, y, z), self.name(x, y + 1, z), self.name(x, y - 1, z)
        if nb == "void": return False
        if not ((_op(n0) or "ladder" in n0) and (_op(n1) or "ladder" in n1)): return False
        if "ladder" in n0: return True
        if n0.endswith("trapdoor") and "ladder" in nb: return True
        return not _op(nb) and "ladder" not in nb
    def reach(self, start, limit=3000000):
        seen = {start}; q = [start]; qi = 0
        while qi < len(q) and len(seen) < limit:
            x, y, z = q[qi]; qi += 1
            if "ladder" in self.name(x, y, z) or self.name(x, y, z).endswith("trapdoor"):
                for dy in (1, -1):
                    c = (x, y + dy, z)
                    if c not in seen and self.stand(*c): seen.add(c); q.append(c)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, nz = x + dx, z + dz
                for dy in (0, 1, -1, -2, -3):
                    ny = y + dy
                    if (nx, ny, nz) in seen or not self.stand(nx, ny, nz): continue
                    if dy == 1 and not _op(self.name(x, y + 2, z)): continue
                    if dy < 0 and not all(_op(self.name(nx, y + k, nz)) for k in range(0, 2)): continue
                    seen.add((nx, ny, nz)); q.append((nx, ny, nz))
        return seen

def cell_c(c): return (cell_x(c[0]) + 1, cell_z(c[1]) + 1)
def verify(sc, mz, lg):
    res = {}; trig = lg.trig_cols
    def safe_get(x, y, z): return "minecraft:stone" if (x, z) in trig and G <= y <= G + 3 else sc.get(x, y, z)
    w = Walk2(safe_get); goal = (404, G + 1, -13)
    starts = {"W": (X0 - 9, G + 1, cell_c(mz.gates["W"])[1]), "N": (cell_c(mz.gates["N"])[0], G + 1, Z0 - 9), "S": (cell_c(mz.gates["S"])[0], G + 1, ZE + 9)}
    res["safe_entrance_to_heart"] = {}
    for g, s0 in starts.items():
        r = w.reach(s0); res["safe_entrance_to_heart"][g] = dict(ok=goal in r, cells=len(r), steps=mz.dist[mz.gates[g]])
    w2 = Walk2(sc.get); r = w2.reach(goal); ex = lg.exit_hall["inside"]; out_pos = (XE + 16, G + 1, TUN_Z)
    res["heart_to_exit_hall"] = ex in r; res["heart_to_outside_east"] = out_pos in r
    res["tunnel_cells_reached"] = sum(1 for c in r if c[1] < G - 2)
    bad = []; pits = []; gates = []
    for t in lg.traps:
        cols = set(map(tuple, t.get("cols", ())))
        if t["kind"] in ("snow", "spike"):
            b = tuple(t["bottom"]); rr = w2.reach(b); fx, fz = frame_for(t["F"], tuple(t["d"])); fr = Frame(sc, fx, fz, tuple(t["d"]))
            P = fr.pos(-3, 1, G + 1); pits.append((t["kind"], P in rr))
            if P not in rr: bad.append(("pit has no way out", t["F"]))
        if t["kind"] == "gate":
            fx, fz = frame_for(t["F"], tuple(t["d"])); fr = Frame(sc, fx, fz, tuple(t["d"]))
            rr = w2.reach(fr.pos(5, 1, G + 1)); lv = fr.pos(7, 0, G + 1); gates.append(lv in rr)
            if lv not in rr: bad.append(("gate lever not reachable from the chamber", t["F"]))
        for (x, z) in cols:
            if cell_of(x, z) in mz.solset: bad.append(("trap column on the safe path", (x, z)))
        if mz.deg(tuple(t["E"])) != 1: bad.append(("trap not at a dead end", t["E"]))
    res["pits_with_exit"] = pits; res["gate_levers_reachable"] = gates; res["problems"] = bad
    return res

# ------------------------------------------------------------------------------------------------------------------------------ signs, commands, map
DIR8 = ["EAST", "SOUTH-EAST", "SOUTH", "SOUTH-WEST", "WEST", "NORTH-WEST", "NORTH", "NORTH-EAST"]
def compass(x, z, tx=406, tz=-12):
    a = math.degrees(math.atan2(tz - z, tx - x)) % 360          # z grows south: atan2(dz,dx) gives 0=east, 90=south
    return DIR8[int(((a + 22.5) % 360) // 45)]
HINTS = {
    "snow": [("WHITE HIDES", "THE DEEP.", "COLD FLOOR,", "WARM SPLASH."), ("SNOW LIES HERE", "BUT DOES NOT", "HOLD YOU.", ""), ("DO NOT TRUST", "WHAT IS SOFT", "AND PALE.", "")],
    "spike": [("PALE FLOORS", "HIDE HUNGRY", "TEETH.", ""), ("LOOK FOR THE", "LITTLE HATCH.", "", "")],
    "arrow": [("A THIN CORD", "GUARDS THIS", "WAY.", ""), ("THE WALLS", "HAVE EYES.", "STEP HIGH.", ""), ("SOMEONE IS", "WATCHING", "KNEE-DEEP.", "")],
    "guard": [("GOLD LIES.", "THE CHEST", "HAS FRIENDS.", ""), ("A TREASURE AT", "THE END?", "THINK AGAIN.", "")],
    "gate": [("DOORS REMEMBER", "WHO PASSED.", "FIND THE TUG", "IN THE WALL."), ("WHAT CLOSES", "BEHIND YOU", "MAY OPEN", "BY HAND.")],
    "fake": [("EXIT? OR", "JUST A DOOR?", "", ""), ("NOT EVERY", "DOOR IS", "A WAY OUT.", "")],
    "web": [("SPIDERS LIVE", "IN QUIET", "PLACES.", "")],
}
def make_signs(mz, lg):
    sg = []; k = 0
    jz = cell_c(mz.gates["W"])[1]
    sg.append(("Labyrinth road", 268, 64, -19, "W", "darkoak", "THE LABYRINTH", "Giant maze", "296, 65, -14", "28 blocks east"))
    sg.append(("Labyrinth West Gate", X0 - 9, G + 1, jz - 6, "W", "darkoak", "THE LABYRINTH", "West Gate", "296, 65, -14", "Traps inside!"))
    nx, nz = cell_c(mz.gates["N"]); sx, sz = cell_c(mz.gates["S"])
    sg.append(("Labyrinth North Gate", nx + 4, G + 1, Z0 - 7, "N", "darkoak", "THE LABYRINTH", "North Gate", f"{nx}, 65, {Z0}", "Traps inside!"))
    sg.append(("Labyrinth South Gate", sx + 4, G + 1, ZE + 7, "S", "darkoak", "THE LABYRINTH", "South Gate", f"{sx}, 65, {ZE}", "Traps inside!"))
    sg.append(("Labyrinth exit", XE + 16, G + 1, TUN_Z + 3, "E", "darkoak", "THE WAY OUT", "You escaped the", "Labyrinth!", f"{XE + 13}, 65, {TUN_Z}"))
    sg.append(("Labyrinth exit hall", XE + 11, G + 1, TUN_Z + 3, "W", "darkoak", "ONE-WAY DOOR", "Opens only from", "the tunnel side", "(no way back)"))
    h = lg.heart
    sg.append(("Heart plaza", HX1 + 2, G + 1, HZ1 + 7, "E", "darkoak", "THE HEART", "Vault of the", "Labyrinth", "Mind the lava!"))
    sg.append(("Vault", 405, G + 1, -14, "S", "darkoak", "TREASURE VAULT", "6 chests", "", ""))
    sg.append(("Vault hatch", 405, G + 1, -10, "E", "darkoak", "THE WAY OUT?", "A hatch in the", "floor... where", "does it lead?"))
    sg.append(("Smugglers tunnel", 420, TF + 1, TUN_Z - 1, "W", "darkoak", "SMUGGLER TUNNEL", "110 blocks east", "Door at the end", "(press button)"))
    for t in lg.traps:
        if t["kind"] == "gate":
            fx, fz = frame_for(t["F"], tuple(t["d"])); fr = Frame(None, fx, fz, tuple(t["d"]))
            x, z = fr.w(6, 0); sg.append((f"Gate lever {t['id']}", x, G + 1, z, card(fr.vec(-1, 0)), "darkoak", "A TUG IN THE", "WALL WILL", "FREE YOU.", ""))
        if t["kind"] == "fake":
            fx, fz = frame_for(t["F"], tuple(t["d"])); fr = Frame(None, fx, fz, tuple(t["d"]))
            x, z = fr.w(6, 0); sg.append((f"Fake exit {t['id']}", x, G + 1, z, card(fr.vec(-1, 0)), "spruce", "EXIT", "-->", "(it is not)", ""))
        # hint sign in the first cell of the branch next to the junction, facing the junction
        br = t["branch_cells"]; bc, jc = br[-2], br[-1]; d = (jc[0] - bc[0], jc[1] - bc[1])
        hx, hz = cell_c(bc); txt = HINTS[t["kind"]][t["id"] % len(HINTS[t["kind"]])]
        sg.append((f"Trap hint {t['id']}", hx, G + 1, hz, card(d), "spruce", *txt))
    # compass hints along the three solution paths
    for g, path in mz.sol.items():
        for n in range(6, len(path) - 4, 11):
            c, nxt = path[n], path[n - 1]
            if len(mz.adj[c]) > 2: continue
            t = (nxt[0] - c[0], nxt[1] - c[1])
            if (path[n + 1][0] - c[0], path[n + 1][1] - c[1]) != (-t[0], -t[1]): continue          # straight cells only
            x, z = cell_c(c); sg.append((f"Compass {g}{n}", x, G + 1, z, card((-t[0], -t[1])), "birch", "THE HEART LIES", "TO THE", compass(x, z), ""))
    return sg
SIGN_FMT = "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}"
def sign_line(s):
    name, x, y, z, d, mat, *ls = s; ls = (list(ls) + ["", "", "", ""])[:4]
    for l in ls:
        if len(l) > 15: print("WARNING: sign line longer than 15:", repr(l))
    return SIGN_FMT.format(name, x, y, z, d, mat, *[l[:15] for l in ls])

def write_prep(out):
    lines = ["# MAZE PREP (apply_fix.sh format): clear everything above the pad - trees, hills, tall grass - over the whole pack footprint.  Run BEFORE placing the pieces.",
             f"# footprint x266..{SC['x2']} z{SC['z1']}..{SC['z2']}, air from y{G + 1} to y{G + 30}.  One ticking area at a time (128x128), fills are 64x64x7 = 28672 blocks."]
    xs = [(266, 393), (394, 521), (522, 549)]; zs = [(-154, -27), (-26, 101), (102, 145)]       # x starts at 266: Fairground/Tarn End lots occupy x<=264
    layers = [(G + 1, G + 7), (G + 8, G + 14), (G + 15, G + 21), (G + 22, G + 28), (G + 29, G + 30)]
    for (xa, xb) in xs:
        for (za, zb) in zs:
            lines.append(f"AREA {xa} {za} {xb} {zb}")
            for sx in range(xa, xb + 1, 64):
                for sz in range(za, zb + 1, 64):
                    ex, ez = min(sx + 63, xb), min(sz + 63, zb)
                    for (y1, y2) in layers: lines.append(f"fill {sx} {y1} {sz} {ex} {y2} {ez} air")
            lines.append("ENDAREA")
    open(os.path.join(out, "prep_cmds.txt"), "w").write("\n".join(lines) + "\n")

def write_post(out, lg):
    items = [("d", p) for p in lg.disp] + [("c", p) for p in lg.chests]
    items.sort(key=lambda it: (it[1][0] // 40, it[1][2] // 40, it[1][0], it[1][2])); lines = ["# POST-PLACEMENT (apply_fix.sh format): arrows into dispensers, loot into chests.  Run AFTER all maze pieces are placed.",
                                                                                                "# NOTE: this server build has no 'item' command (Unknown command: item) - 'replaceitem block ... slot.container N <item> <count>' is the verified syntax."]
    groups = []
    for kind, p in items:
        for g in groups:
            xs_ = [q[1][0] for q in g] + [p[0]]; zs_ = [q[1][2] for q in g] + [p[2]]
            if max(xs_) - min(xs_) <= 60 and max(zs_) - min(zs_) <= 60: g.append((kind, p)); break
        else: groups.append([(kind, p)])
    for g in groups:
        xa, xb = min(q[1][0] for q in g) - 8, max(q[1][0] for q in g) + 8; za, zb = min(q[1][2] for q in g) - 8, max(q[1][2] for q in g) + 8
        lines.append(f"AREA {xa} {za} {xb} {zb}")
        for kind, p in g:
            if kind == "d":
                for slot in (0, 1): lines.append(f"replaceitem block {p[0]} {p[1]} {p[2]} slot.container {slot} arrow 64")
            else: lines.append(f'loot insert {p[0]} {p[1]} {p[2]} loot "{p[3]}"')
        lines.append("ENDAREA")
    open(os.path.join(out, "post_cmds.txt"), "w").write("\n".join(lines) + "\n")

def render_png(path, mz, O, lg, sc, scale=3):
    from PIL import Image, ImageDraw
    W = SIZE * scale; im = Image.new("RGB", (W + 40 * scale, W + 20 * scale), (30, 60, 30)); px = im.load()
    ox, oz = 0, 0
    for dx in range(SIZE):
        for dz in range(SIZE):
            col = (205, 195, 150) if O[dx][dz] else (45, 70, 45) if zone(dx, dz) in ("garden", "thorn") else (85, 85, 95)
            for a in range(scale):
                for b in range(scale): px[dx * scale + a, dz * scale + b] = col
    d = ImageDraw.Draw(im)
    def P(x, z): return ((x - X0) * scale + scale // 2, (z - Z0) * scale + scale // 2)
    colors = {"W": (0, 170, 255), "N": (255, 120, 0), "S": (200, 0, 200)}
    for g, pth in mz.sol.items():
        pts = [P(*cell_c(c)) for c in pth]; d.line(pts, fill=colors[g], width=2)
    for t in lg.traps:
        x, z = P(*frame_for(t["E"], tuple(t["d"]))[:2]); c = {"snow": (255, 255, 255), "spike": (255, 255, 0), "arrow": (255, 0, 0), "guard": (255, 100, 100), "gate": (0, 255, 0), "fake": (255, 160, 0), "web": (180, 180, 180)}[t["kind"]]
        d.ellipse([x - 5, z - 5, x + 5, z + 5], fill=c, outline=(0, 0, 0))
    d.line([P(407, TUN_Z), P(XE + 4, TUN_Z)], fill=(0, 0, 255), width=3)
    d.rectangle([P(HX1, HZ1), P(HX2 + 1, HZ2 + 1)], outline=(255, 215, 0), width=2)
    im.save(path)


WHAT = {
    "snow": ("Hidden pit", "white powder-snow floor (3x3, looks like a snow patch) over a 4-deep pit, 2 blocks of water; fall 2 = no damage", "wooden hatch in the floor 1 block before the snow + ladder up the shaft (swim to the shaft, climb, open the hatch)"),
    "spike": ("Spike pit", "same white powder-snow floor over a 5-deep pit with pointed dripstone on a dripstone floor; fall 5 = about 2 hearts (mild)", "wooden hatch in the floor 1 block before the snow + ladder up the shaft"),
    "arrow": ("Arrow gallery", "tripwire string across the corridor (hooks in the wall posts) -> 2 dispensers (64+64 arrows each) shoot across the corridor at head height from arrow slits", "walk back; the string re-arms by itself"),
    "guard": ("Guarded chest", "as the arrow gallery, plus a loot chest at the dead end (bait)", "walk back; the string re-arms by itself"),
    "gate": ("Closing gate", "tripwire at the chamber entrance -> hook powers a block above piston 1, which pushes a redstone block (latch) -> torch under the door's floor block goes out -> iron door (open at rest) slams shut behind you", "pull the hidden lever in the wall niche at the far left of the chamber: piston 2 pushes the redstone block back, the door re-opens; lever back OFF to re-arm"),
    "fake": ("Fake exit", "iron door that never opens + a stone button beside it; pressing the button powers a dispenser in the wall that fires an arrow along the centre lane", "walk back"),
    "web": ("Cobweb thicket", "3x3 cobwebs (head and feet height) slow you down; harmless", "walk through / break the webs"),
}
def write_trap_report(path, mz, lg, ver):
    L = ["# Labyrinth - trap table, solution and checks (generated by tools/maze_build.py)", "",
         f"Site: maze body x{X0}..{XE} z{Z0}..{ZE} (222 x 222, {N}x{N} cells of 3x3 floor, 2-thick walls 5 high, outer ring 7 high), floor top y{G}, feet y{G + 1}. Heart plaza x{HX1}..{HX2} z{HZ1}..{HZ2}, vault centre (406,{G + 1},-12).", "",
         "## Entrances and the safe solution (no trap trigger on it - checked by BFS with every trigger column walled off)", "",
         "| gate | gate cell centre (x,z) | cells to the heart | blocks (approx) |", "|---|---|---|---|"]
    for g, c in mz.gates.items(): L.append(f"| {g} | {cell_c(c)[0]}, {cell_c(c)[1]} | {mz.dist[c]} | {mz.dist[c] * PITCH} |")
    L += ["", "Turn-by-turn (each number = cells of 5 blocks; E = +x, S = +z; compass hint signs along the way tell the truth: 'THE HEART LIES TO THE ...'):", ""]
    for g, pth in mz.sol.items():
        runs = []
        for a, b in zip(pth, pth[1:]):
            dd = card((b[0] - a[0], b[1] - a[1]))
            if runs and runs[-1][0] == dd: runs[-1][1] += 1
            else: runs.append([dd, 1])
        L.append(f"- **{g} gate**: " + " ".join(f"{d}{n}" for d, n in runs)); L.append("")
    L += ["Cell centre coordinates of every step: `tools/maze_solution.txt`.  Exit route: vault hatch (407,65,-11) -> ladder down -> tunnel east along z=-11 (x407..%d) -> iron door at x=%d (press the wooden button on its west face) -> stairs up -> Exit Hall (x%d..%d)." % (XE + 3, XE + 3, XE + 3, XE + 13), "",
          "## Traps (%d)" % len(lg.traps), "", "| # | type | dead end (cell centre x,z) | trigger / effect | way out | hint sign |", "|---|---|---|---|---|---|"]
    for t in lg.traps:
        nm, eff, way = WHAT[t["kind"]]; ex, ez = cell_c(tuple(t["E"])); fx, fz = cell_c(tuple(t["F"]))
        cols = sorted(set(map(tuple, t.get("cols", ())))); loc = f"x{min(c[0] for c in cols)}..{max(c[0] for c in cols)} z{min(c[1] for c in cols)}..{max(c[1] for c in cols)}"
        extra = ""
        if t["kind"] in ("snow", "spike"): extra = f"; hatch at {tuple(t['exit'])[0]},{G},{tuple(t['exit'])[2]}"
        if t["kind"] == "gate": extra = f"; lever {tuple(t['lever'])}, door {tuple(t['door'])}"
        if t["kind"] == "fake": extra = f"; door {tuple(t['door'])}, button {tuple(t['button'])}"
        if t["disp"]: extra += "; dispensers " + ", ".join(f"{p[0]},{p[1]},{p[2]}" for p in t["disp"])
        if t["chest"]: extra += "; chest " + ", ".join(f"{c[0]},{c[1]},{c[2]}" for c in t["chest"])
        h = " / ".join(x for x in HINTS[t["kind"]][t["id"] % len(HINTS[t["kind"]])] if x)
        L.append(f"| {t['id']} | {nm} | {ex}, {ez} (branch {t['branch_len']} cells long) | {eff}. Trigger columns {loc}{extra} | {way} | {h} |")
    L += ["", "## Offline checks (scene.Walk BFS on the generated blocks)", "", "```", json.dumps(ver, indent=1, default=str), "```", ""]
    open(path, "w").write("\n".join(L))

def write_outputs(out, sc, mz, O, lg, ver):
    cmds = sc.save(out, "maze"); write_prep(out); write_post(out, lg)
    os.makedirs(os.path.join(os.path.dirname(HERE), "reports"), exist_ok=True); write_trap_report(os.path.join(os.path.dirname(HERE), "reports", "maze_traps.md"), mz, lg, ver)
    sg = make_signs(mz, lg)
    open(os.path.join(HERE, "maze_signs.txt"), "w").write("\n".join(sign_line(s) for s in sg) + "\n")
    open(os.path.join(out, "maze_signs.txt"), "w").write("\n".join(sign_line(s) for s in sg) + "\n")
    try: render_png(os.path.join(out, "maze_map.png"), mz, O, lg, sc)
    except Exception as e: print("png skipped:", e)
    data = dict(site=dict(X0=X0, Z0=Z0, XE=XE, ZE=ZE, G=G, N=N, pieces=len(cmds)), gates={g: dict(cell=list(c), x=cell_c(c)[0], z=cell_c(c)[1], steps=mz.dist[c]) for g, c in mz.gates.items()},
                solution={g: [dict(cell=list(c), x=cell_c(c)[0], z=cell_c(c)[1]) for c in reversed(p)] for g, p in mz.sol.items()},
                traps=[{k: v for k, v in t.items() if k not in ("cols", "shaft")} for t in lg.traps], loops=[[list(a), list(b)] for a, b in mz.loops], verify=ver, terrain=lg.terrain, light=lg.light,
                chests=[list(c) for c in lg.chests], dispensers=[list(c) for c in lg.disp])
    json.dump(data, open(os.path.join(out, "maze_data.json"), "w"), indent=1, default=str)
    json.dump(dict(traps=data["traps"], gates=data["gates"]), open(os.path.join(HERE, "maze_traps.json"), "w"), indent=1, default=str)
    sol = []
    for g, path in mz.sol.items():
        sol.append(f"# {g} gate -> heart: {len(path) - 1} cells from the gate cell {cell_c(path[0])}; list = world (x,z) of each 3x3 cell centre, walk in order")
        sol.append(" ".join(f"{cell_c(c)[0]},{cell_c(c)[1]}" for c in path))
        runs = []; last = None
        for a, b in zip(path, path[1:]):
            dd = card((b[0] - a[0], b[1] - a[1]))
            if runs and runs[-1][0] == dd: runs[-1][1] += 1
            else: runs.append([dd, 1])
        sol.append("turns (cells of 5 blocks): " + ", ".join(f"{d}{n}" for d, n in runs)); sol.append("")
    sol.append("# heart -> exit: vault centre 406,-12 ; hatch (407,65,-11) in the pedestal corner ; ladder down 6 ; tunnel east along z=-11 to the one-way door at x=%d (press the wooden button on its west face) ; stairs up to the Exit Hall ; hall door east x=%d" % (XE + 3, XE + 13))
    open(os.path.join(HERE, "maze_solution.txt"), "w").write("\n".join(sol) + "\n")
    return cmds

# ------------------------------------------------------------------------------------------------------------------------------ lab test yard (every trap module, 4 orientations)
def build_yard(out):
    sc = S.Scene(3000, 3000, 3119, 3059, G - 16, G + 16); lg = Log(); info = []
    sc.fill(3000, G - 16, 3000, 3119, G - 1, 3059, "stone"); sc.fill(3000, G, 3000, 3119, G, 3059, "stone_bricks"); sc.fill(3000, G + 1, 3000, 3119, G + 12, 3059, "air")
    kinds = [("arrow", (1, 0)), ("arrow", (-1, 0)), ("arrow", (0, 1)), ("arrow", (0, -1)), ("gate", (1, 0)), ("gate", (-1, 0)), ("gate", (0, 1)), ("gate", (0, -1)),
             ("snow", (1, 0)), ("snow", (0, 1)), ("spike", (-1, 0)), ("spike", (0, -1)), ("fake", (1, 0)), ("fake", (-1, 0)), ("guard", (0, 1)), ("web", (0, -1))]
    for k, (kind, d) in enumerate(kinds):
        cx, cz = 3010 + (k % 4) * 28, 3010 + (k // 4) * 14
        ox, oz = cx, cz
        if d == (-1, 0): ox = cx + 8
        if d == (0, 1): oz = cz - 4
        if d == (0, -1): oz = cz + 8; ox = cx
        fr = Frame(sc, ox, oz, d)
        # corridor from u=-8..9 with walls
        for u in range(-8, 10):
            for v in (-2, -1, 3, 4):
                for y in range(G + 1, G + 6): fr.set(u, v, y, "stone_bricks")
        for u in (8, 9):
            for v in range(0, 3):
                for y in range(G + 1, G + 6): fr.set(u, v, y, "stone_bricks")
        if kind in ("snow", "spike"): info.append(dict(kind=kind, d=d, **mod_pit(fr, lg, kind), frame=(ox, oz)))
        elif kind in ("arrow", "guard"):
            info.append(dict(kind=kind, d=d, **mod_arrow(fr, lg), frame=(ox, oz)))
            if kind == "guard": bait_chest(fr, lg, "chests/simple_dungeon")
        elif kind == "gate": info.append(dict(kind=kind, d=d, **mod_gate(fr, lg), frame=(ox, oz)))
        elif kind == "fake": info.append(dict(kind=kind, d=d, **mod_fake_exit(fr, lg), frame=(ox, oz)))
        elif kind == "web": info.append(dict(kind=kind, d=d, **mod_cobweb(fr, lg), frame=(ox, oz)))
    cmds = sc.save(out, "yard")
    json.dump(dict(info=info, disp=[list(p) for p in lg.disp], chests=[list(c) for c in lg.chests]), open(os.path.join(out, "yard.json"), "w"), default=str, indent=1)
    print("yard pieces", len(cmds), "dispensers", len(lg.disp))

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if "--yard" in sys.argv: build_yard(out); sys.exit(0)
    sc, mz, O, lg = make_scene()
    print("terrain", lg.terrain, "| traps", len(lg.traps), "dispensers", len(lg.disp), "chests", len(lg.chests))
    ver = {} if os.environ.get("FAST") else verify(sc, mz, lg); print(json.dumps(ver, default=str)[:1500])
    cmds = write_outputs(out, sc, mz, O, lg, ver); print("pieces", len(cmds))
