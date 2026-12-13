"""Helpers shared by the area generators (wall_build.py, outpost_build.py): blended ground, half-step paths, curved roofs, packs and checks."""
import json, math, os, random, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.dirname(HERE) + "/castle"]
from scene import Scene, Walk
from bldg import stair, slab as _slab
def slab(mat, top=False): return _slab({"gold_block": "bamboo"}.get(mat, mat), top)            # there is no gold slab in the game
from ground import Ground
LANT, LANTH = 'lantern ["hanging"=false]', 'lantern ["hanging"=true]'
DXZ = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}
def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)
def air(n): return n in ("void", "minecraft:air", "air")
class Site:
    def __init__(self, S, g, seed=1): self.S, self.g, self.rng, self.h, self.path = S, g, random.Random(seed), {}, set()          # h = new ground height where it was changed
    def gy(self, x, z): return self.h.get((x, z), self.g.nat(x, z))
    def column(self, x, z, h, top, under="dirt", clear=20):
        n = self.g.nat(x, z); self.S.fill(x, min(n, h) - 3, z, x, h - 1, z, under); self.S.set(x, h, z, top); self.S.fill(x, h + 1, z, x, max(n, h, self.g.rawtop(x, z)) + clear, z, "air"); self.h[(x, z)] = h
    def pad(self, inside, box, y, blend, top, under="dirt", clear=20, skip=lambda x, z: False):
        """flat ground at height y where inside(x, z) <= 0 (signed distance), eased into the natural ground over `blend` blocks"""
        for x in range(box[0], box[2] + 1):
            for z in range(box[1], box[3] + 1):
                d = inside(x, z)
                if d > blend or skip(x, z) or (d > 0 and self.g.wet(x, z)): continue                     # leave natural ponds and rivers alone
                n = self.g.nat(x, z); h = y if d <= 0 else round(y + (n - y) * ease(d / blend)); self.column(x, z, h, top(x, z) if callable(top) else top, under, clear if d < blend - 2 else 3)
    def lane(self, pts, half, surf, rim=None, lamp=None, slope=.45, y0=None, y1=None, side=5, under="dirt", every=12, skip=lambda x, z: False):
        """a walkable path along a polyline: the height changes in half steps (slabs), so nobody has to jump"""
        L = line(pts); hs = [self.gy(round(x), round(z)) for x, z in L]; hs = [sum(hs[max(0, i - 5):i + 6]) / len(hs[max(0, i - 5):i + 6]) for i in range(len(hs))]
        if y0 is not None: hs = [min(max(h, y0 - slope * i), y0 + slope * i) for i, h in enumerate(hs)]
        if y1 is not None: hs = [min(max(h, y1 - slope * (len(hs) - 1 - i)), y1 + slope * (len(hs) - 1 - i)) for i, h in enumerate(hs)]
        for i in range(1, len(hs)): hs[i] = min(max(hs[i], hs[i - 1] - slope), hs[i - 1] + slope)
        for i in range(len(hs) - 2, -1, -1): hs[i] = min(max(hs[i], hs[i + 1] - slope), hs[i + 1] + slope)
        W = {}
        for i, (x, z) in enumerate(L):
            for a in range(-half - side, half + side + 1):
                for b in range(-half - side, half + side + 1):
                    c = (round(x) + a, round(z) + b); d = math.hypot(c[0] - x, c[1] - z)
                    if d <= half + side and (c not in W or d < W[c][0]): W[c] = (d, i)
        for (x, z), (d, i) in W.items():
            if skip(x, z) or (d > half + .5 and ((x, z) in self.path or self.g.wet(x, z))): continue
            h2 = round(hs[i] * 2); h = h2 // 2
            if d <= half + .5:
                self.path.add((x, z))
                m = surf[0] if isinstance(surf, (list, tuple)) else surf; self.column(x, z, h, self.rng.choice(surf[0]) if isinstance(surf[0], (list, tuple)) else m, under, 12)
                if h2 % 2: self.S.set(x, h + 1, z, slab(surf[1]))
            else:
                n = self.g.nat(x, z); t = ease((d - half) / side); e = round(h + (n - h) * t)
                if (x, z) not in self.h or self.h[(x, z)] != e: self.column(x, z, e, rim or "grass_block", under, 4)
        if lamp:
            for i in range(every // 2, len(L) - 3, every):
                x, z = L[i]; dx, dz = L[min(i + 1, len(L) - 1)][0] - x, L[min(i + 1, len(L) - 1)][1] - z; n = math.hypot(dx, dz) or 1; s = 1 if (i // every) % 2 else -1; q = half + 1.6
                px, pz = round(x - dz / n * q * s), round(z + dx / n * q * s)
                if not skip(px, pz): lamp(px, self.gy(px, pz) + 1, pz)
        return L, hs
def line(pts, step=1.0):
    out = []
    for (a, b), (c, d) in zip(pts, pts[1:]):
        n = max(1, round(math.hypot(c - a, d - b) / step)); out += [(a + (c - a) * k / n, b + (d - b) * k / n) for k in range(n)]
    return out + [pts[-1]]
def curve(pts, n=12):
    """Catmull-Rom through the points"""
    P = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n; out.append(tuple(.5 * (2 * P[i][j] + (P[i + 1][j] - P[i - 1][j]) * t + (2 * P[i - 1][j] - 5 * P[i][j] + 4 * P[i + 1][j] - P[i + 2][j]) * t * t + (3 * P[i][j] - P[i - 1][j] - 3 * P[i + 1][j] + P[i + 2][j]) * t ** 3) for j in range(len(P[i]))))
    return out + [tuple(pts[-1])]
def roof(S, cx, cz, hx, hz, y, mat, ridge, full=None, stop=0, lift=2):
    """East Asian hip roof: flat wide eaves that get steeper towards the ridge, corners turned up.  hx, hz = half size at the eaves; returns the height of the top.  stop = leave a flat opening of that half size"""
    full = full or mat; k = 0; yy = y; n = min(hx, hz)
    while hx - k >= 0 and hz - k >= 0 and min(hx - k, hz - k) >= stop:
        a, b = hx - k, hz - k
        for x in range(cx - a, cx + a + 1):
            for z in range(cz - b, cz + b + 1):
                ex, ez = abs(x - cx) == a, abs(z - cz) == b
                if not (ex or ez): continue
                if k == 0: S.set(x, yy, z, slab(mat))
                else:
                    d = "S" if z == cz - b else "N" if z == cz + b else "E" if x == cx - a else "W"
                    S.set(x, yy, z, full if a == 0 or b == 0 else stair(mat, d))
                    if k >= 2: S.set(x, yy - 1, z, full)
        if k == 0:
            for sx in (-1, 1):
                for sz in (-1, 1):
                    S.set(cx + sx * hx, yy + 1, cz + sz * hz, slab(mat)); S.set(cx + sx * hx, yy, cz + sz * hz, full)
                    if lift > 1: S.set(cx + sx * (hx + 1), yy + 1, cz + sz * (hz + 1), full); S.set(cx + sx * (hx + 1), yy + 2, cz + sz * (hz + 1), slab(ridge))
        k += 1
        if k >= 2: yy += 1
        elif k == 1: yy += 0
    if not stop:
        a, b = max(0, hx - n), max(0, hz - n); S.fill(cx - a, yy, cz - b, cx + a, yy, cz + b, slab(ridge) if a or b else ridge)
        if a or b:
            for s in (-1, 1): S.set(cx + s * a, yy, cz + s * b, ridge); S.set(cx + s * (a + (1 if a else 0)), yy + 1, cz + s * (b + (1 if b else 0)), slab(ridge))
    return yy
def topmap(S, fn):
    out = []
    for x in range(S.x1 + S.x1 % 2, S.x2 + 1, 2):
        for z in range(S.z1 + S.z1 % 2, S.z2 + 1, 2):
            for y in range(S.y1, S.y0, -1):
                b = S.get(x, y, z)
                if not air(b) and "glass" not in b: out.append((x, z, y, b)); break
    json.dump(out, open(fn, "w"))
def pack(dirname, name, uid, ver=(1, 0, 0)):
    json.dump({"format_version": 2, "header": {"name": name, "description": "Structure pieces. Made locally.", "uuid": uid + "01", "version": list(ver), "min_engine_version": [1, 21, 0]}, "modules": [{"type": "data", "uuid": uid + "02", "version": list(ver)}]}, open(dirname + "/manifest.json", "w"), indent=1)
def walkcheck(S, site, start, goals, limit=900000):
    """offline walk without jumping; ground outside the build = the surveyed ground"""
    def get(x, y, z):
        n = S.get(x, y, z)
        if n != "void": return n
        if (x, z) not in site.h: return "minecraft:stone"                    # stay on the built area, do not wander over the open country
        return "minecraft:stone" if y <= site.g.nat(x, z) else "minecraft:air"
    def stand_ok(p): return w.stand(*p)
    w = Walk(get, jump=False); seen = w.reach(start, limit); bad = {k: p for k, p in goals.items() if p not in seen}
    print("walk: cells", len(seen), "| goals", len(goals), "| NOT reached:", {k: (p, [get(p[0], p[1] + d, p[2]).split(":")[-1].split("[")[0] for d in (-1, 0, 1)], min((math.dist(p, q), q) for q in seen if abs(q[0] - p[0]) < 9 and abs(q[2] - p[2]) < 9) if any(abs(q[0] - p[0]) < 9 and abs(q[2] - p[2]) < 9 for q in seen) else None) for k, p in bad.items()}); return seen
