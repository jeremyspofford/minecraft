#!/usr/bin/env python3
"""Scene: a world-coordinate drawing surface (real world y) stored as P x P column pieces, for builds that sit outside the 30x30 Metro/Harbor tile grid
(islands, the boardwalk pier, the cruise ship...).  Same set/fill/get API as harbor_build.Canvas (so bldg.B(cv, 0, 0, 0) works), plus:
  save(outdir, prefix)  -> structures/cw/<prefix>_<i>_<j>.mcstructure (only pieces that were touched) and the `structure load` lines
  seafloor(x, z)        -> natural top-solid height from the surveys (tools/hmap_*.txt)
  Walk                  -> offline walkability BFS over a Scene (so chambers/corridors can be checked before anything is placed)
Pieces are 60x60 columns (the structure-load limit is 64)."""
import os, re, math, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mcstruct import Struct

class Scene:
    def __init__(self, x1, z1, x2, z2, y0, y1, P=60):
        self.x1, self.z1, self.x2, self.z2, self.y0, self.y1, self.P = x1, z1, x2, z2, y0, y1, P
        self.H = y1 - y0 + 1; self.t = {}; self.dirty = set()
    def _piece(self, x, z, create=True):
        i, j = (x - self.x1) // self.P, (z - self.z1) // self.P
        if (i, j) not in self.t:
            if not create: return None, i, j
            s = Struct(self.P, self.H, self.P); s.fill_all("void"); self.t[(i, j)] = s
        return self.t[(i, j)], i, j
    def set(self, x, y, z, b):
        if not (self.x1 <= x <= self.x2 and self.z1 <= z <= self.z2 and self.y0 <= y <= self.y1): return
        s, i, j = self._piece(x, z); s.set(x - self.x1 - i * self.P, y - self.y0, z - self.z1 - j * self.P, b); self.dirty.add((i, j))
    def fill(self, x1, y1, z1, x2, y2, z2, b):
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2))
        x1, x2 = max(x1, self.x1), min(x2, self.x2); z1, z2 = max(z1, self.z1), min(z2, self.z2); y1, y2 = max(y1, self.y0), min(y2, self.y1)
        if x1 > x2 or y1 > y2 or z1 > z2: return
        for i in range((x1 - self.x1) // self.P, (x2 - self.x1) // self.P + 1):
            for j in range((z1 - self.z1) // self.P, (z2 - self.z1) // self.P + 1):
                ox, oz = self.x1 + i * self.P, self.z1 + j * self.P
                s, _, _ = self._piece(ox, oz)
                s.fill(max(x1, ox) - ox, y1 - self.y0, max(z1, oz) - oz, min(x2, ox + self.P - 1) - ox, y2 - self.y0, min(z2, oz + self.P - 1) - oz, b); self.dirty.add((i, j))
    def get(self, x, y, z):
        if not (self.x1 <= x <= self.x2 and self.z1 <= z <= self.z2 and self.y0 <= y <= self.y1): return "void"
        s, i, j = self._piece(x, z, create=False)
        if s is None: return "void"
        return s.get(x - self.x1 - i * self.P, y - self.y0, z - self.z1 - j * self.P)
    def save(self, outdir, prefix):
        os.makedirs(os.path.join(outdir, "structures", "cw"), exist_ok=True); cmds = []
        for (i, j) in sorted(self.dirty):
            s = self.t[(i, j)]; name = f"{prefix}_{i}_{j}"; sx, sy, sz = s.sx, s.sy, s.sz
            ys = [y for y in range(sy) if any(s.cells[(x * sy + y) * sz + z] != -1 for x in range(sx) for z in range(sz))]
            if not ys: continue
            lo, hi = ys[0], ys[-1]; t = Struct(sx, hi - lo + 1, sz); t.palette = s.palette; t.pidx = s.pidx
            t.cells = [c for x in range(sx) for c in s.cells[(x * sy + lo) * sz:(x * sy + hi + 1) * sz]]
            t.save(os.path.join(outdir, "structures", "cw", name + ".mcstructure"))
            cmds.append(f"structure load cw:{name} {self.x1 + i * self.P} {self.y0 + lo} {self.z1 + j * self.P}")
            print(f"  {name}: y {self.y0 + lo}..{self.y0 + hi} palette {len(s.palette)} support fixes {getattr(t, 'support_fixes', None)}")
        open(os.path.join(outdir, "place_cmds.txt"), "w").write("\n".join(cmds) + "\n")
        return cmds

# ---------------------------------------------------------------- natural sea floor from the surveys (top solid block; land >= 63)
_FLOOR = {}; _STEP = {}
def _load():
    for fn in ("hmap_south.txt", "hmap_south2.txt", "hmap_east.txt"):
        p = os.path.join(HERE, fn)
        if not os.path.exists(p): continue
        for line in open(p, errors="replace"):
            m = re.search(r"z=(-?\d+) x1=(-?\d+) step=(\d+) ([-0-9,]+)\|(\S+)", line)
            if not m: continue
            z, x1, st = int(m.group(1)), int(m.group(2)), int(m.group(3))
            for k, y in enumerate(int(v) for v in m.group(4).split(",")):
                if y > -900: _FLOOR[(x1 + k * st, z)] = y; _STEP[(x1 + k * st, z)] = st
def seafloor(x, z):
    """nearest surveyed sample (None when unsurveyed)"""
    if not _FLOOR: _load()
    for st in (2, 4):
        c = (round(x / st) * st, round(z / st) * st)
        if c in _FLOOR: return _FLOOR[c]
    best = None
    for dx in (-4, -2, 0, 2, 4):
        for dz in (-4, -2, 0, 2, 4):
            c = (round(x / 2) * 2 + dx, round(z / 2) * 2 + dz)
            if c in _FLOOR: best = _FLOOR[c] if best is None else max(best, _FLOOR[c])
    return best

# ---------------------------------------------------------------- offline walkability
SOLID_NOT = re.compile(r"(^|:)(air|void|water|flowing_water|lava|flowing_lava|[a-z_]*_carpet|[a-z_]*_pressure_plate|[a-z_]*_button|torch|soul_torch|lantern|soul_lantern|ladder|vine|rail|"
                       r"[a-z_]*_door|[a-z_]*_sign|[a-z_]*_wall_sign|[a-z_]*_banner|[a-z_]*_candle|short_grass|tall_grass|fern|dead_bush|[a-z_]*flower[a-z_]*|[a-z_]*_sapling|light_block|"
                       r"cobweb|redstone_wire|lever|tripwire|tripwire_hook|snow_layer|moss_carpet|glow_lichen|hanging_roots|sweet_berry_bush|bamboo|sugar_cane|poppy|dandelion|"
                       r"melon_stem|pumpkin_stem|wheat|[a-z_]*_fence_gate|[a-z_]*_trapdoor|[a-z_]*_hanging_sign|pointed_dripstone|amethyst_cluster|[a-z_]*_bud|chain|end_rod|scaffolding)$")
def is_open(n): return bool(SOLID_NOT.search(n))
def is_step(n): return n.endswith("_stairs") or n.endswith("_slab") or n == "minecraft:snow_layer"
class Walk:
    """BFS for a walker that cannot jump: feet+head cells open, support below solid; +-1 height changes only over stairs/slabs/ladders-free; drops up to 3."""
    def __init__(self, get, jump=True): self.get = get; self.cache = {}; self.jump = jump
    def name(self, x, y, z):
        k = (x, y, z)
        if k not in self.cache: self.cache[k] = self.get(x, y, z)
        return self.cache[k]
    def stand(self, x, y, z):                      # feet cell (x,y,z)
        n0, n1, nb = self.name(x, y, z), self.name(x, y + 1, z), self.name(x, y - 1, z)
        if nb == "void": return False
        return is_open(n0) and is_open(n1) and not is_open(nb)
    def reach(self, start, limit=400000, climb=None):
        seen = {start}; q = [start]; qi = 0
        while qi < len(q) and len(seen) < limit:
            x, y, z = q[qi]; qi += 1
            sup = self.name(x, y - 1, z)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, nz = x + dx, z + dz
                for dy in (0, 1, -1, -2, -3):
                    ny = y + dy
                    if (nx, ny, nz) in seen or not self.stand(nx, ny, nz): continue
                    if dy == 1:
                        if not (self.jump or is_step(self.name(nx, ny - 1, nz)) or is_step(sup)): continue
                        if not is_open(self.name(x, y + 2, z)): continue             # head room to step up
                    if dy < 0 and not all(is_open(self.name(nx, y + k, nz)) for k in range(0, 2)): continue
                    seen.add((nx, ny, nz)); q.append((nx, ny, nz))
        return seen
