#!/usr/bin/env python3
"""deep-atlantis feature generator (owned by the deep-atlantis agent): writes apply_fix command lists (fixes/deep-atlantis/*.txt) for
  * Deepholm 'Crystal Plaza' light floor: ONE lever on a console at the west edge of the market plaza switches a redstone bus under the plaza paving; stub + redstone lamp pairs light stained-glass floor tiles.
  * Atlantis 'Avenue Lights': the same circuit under the main dome's avenues, lever at the lift exit.
Bedrock facts (from the Harbor-pier agent's lab tests, reports/harbor-pier.md, re-tested in this agent's own lab): a dust cell with ONE connection also powers the block at its opposite end
(bus -> stub dust -> lamp); a lamp beside a straight bus line does NOT light; a repeater's `minecraft:cardinal_direction` names its INPUT side; a lever on a conductive block powers the dust under the block.
Everything is generated in the OFF state (lever off, dust power 0, lamps unlit).   usage: deepatl_features.py <deep|atl|labtest> <outfile> [ox oz]
"""
import sys

GLASS = ["light_blue", "pink", "yellow", "lime", "orange", "magenta", "cyan", "white"]

class Plan:
    """collects setblock lines for a lamp floor; FY = floor block y (lamps / dust one below it, glass inlays AT the floor)."""
    def __init__(self, FY): self.FY = FY; self.cmds = []; self.lamps = []; self.reps = []; self.dust = []; self.cells = {}; self.lever = None
    def put(self, x, y, z, block, tag):
        if (x, y, z) in self.cells: raise SystemExit(f"cell {(x, y, z)} used twice: {self.cells[(x, y, z)]} / {tag}")
        self.cells[(x, y, z)] = tag; self.cmds.append(f"setblock {x} {y} {z} {block}")
    def dustcell(self, x, z): self.put(x, self.FY - 1, z, 'redstone_wire ["redstone_signal"=0]', "dust"); self.dust.append((x, z))
    def repeater(self, x, z, inp): self.put(x, self.FY - 1, z, f'unpowered_repeater ["minecraft:cardinal_direction"="{inp}","repeater_delay"=0]', "rep"); self.reps.append((x, z, inp))
    def lamp(self, x, z, col):
        self.put(x, self.FY - 1, z, "redstone_lamp", "lamp"); self.cmds.append(f"setblock {x} {self.FY} {z} {col}_stained_glass"); self.lamps.append((x, z))
    def island(self, x, z): return self.cells.get((x, self.FY - 1, z))

def lever_console(P, cx, cz, block="polished_blackstone"):
    """console block at floor level (cx, FY, cz) with the lever on top (OFF); the dust cell under it is the trunk centre"""
    P.cmds.append(f"setblock {cx} {P.FY} {cz} {block}")
    P.cmds.append(f'setblock {cx} {P.FY + 1} {cz} lever ["lever_direction"="up_north_south","open_bit"=false]'); P.lever = (cx, P.FY + 1, cz)
    P.dustcell(cx, cz)

def trunk(P, tx, zs, zlever):
    for z in zs:
        if z != zlever: P.dustcell(tx, z)

def bus_x(P, z, x_from, x_to, ok_lamp, ok_stub, col0=0, rep_every=9, forbid=(), first_rep=True):
    """E-W bus on row z from x_from to x_to (either direction): repeater on the first cell (regenerates the signal after the trunk) and every `rep_every` cells, stubs + lamps (+ glass inlay) every 2nd cell"""
    step = 1 if x_to >= x_from else -1; inp = "west" if step == 1 else "east"; n = 0; last = 0
    for k, x in enumerate(range(x_from, x_to + step, step)):
        if (k == 0 and first_rep) or (k - last >= rep_every and k % 2 == 1 and (x, z) not in forbid): P.repeater(x, z, inp); last = k; continue
        P.dustcell(x, z)
        if k % 2 == 0:
            for sd in (-1, 1):
                lz = z + 2 * sd
                if ok_lamp(x, lz) and ok_stub(x, z + sd) and P.island(x, lz) is None and P.island(x, z + sd) is None:
                    P.dustcell(x, z + sd); P.lamp(x, lz, GLASS[(col0 + n) % len(GLASS)]); n += 1
    return n

def bus_z(P, x, z_from, z_to, ok_lamp, ok_stub, col0=0, rep_every=9, forbid=(), first_rep=True):
    """N-S bus on column x (same rules, stubs to the east / west)"""
    step = 1 if z_to >= z_from else -1; inp = "north" if step == 1 else "south"; n = 0; last = 0
    for k, z in enumerate(range(z_from, z_to + step, step)):
        if (k == 0 and first_rep) or (k - last >= rep_every and k % 2 == 1 and (x, z) not in forbid): P.repeater(x, z, inp); last = k; continue
        P.dustcell(x, z)
        if k % 2 == 0:
            for sd in (-1, 1):
                lx = x + 2 * sd
                if ok_lamp(lx, z) and ok_stub(x + sd, z) and P.island(lx, z) is None and P.island(x + sd, z) is None:
                    P.dustcell(x + sd, z); P.lamp(lx, z, GLASS[(col0 + n) % len(GLASS)]); n += 1
    return n

# ------------------------------------------------------------------------------------------------ Deepholm
def deepholm():
    """plaza floor x156..176 z40..48 (smooth_stone / polished_andesite checker at y64, stone below), fountain basin x163..169 z43..49 stays untouched, the Fair-line gravel/rails at z<=40 for x<=159 too.
    Console (157,64,44), lever (157,65,44); trunk x=157 z42..46; buses z=42 and z=46 running east from x=158."""
    P = Plan(64)
    paved = lambda x, z: 156 <= x <= 176 and 41 <= z <= 48 and not (163 <= x <= 169 and 43 <= z <= 49) or (z == 40 and 160 <= x <= 176)
    ok_stub = lambda x, z: 158 <= x <= 176 and 41 <= z <= 47
    lever_console(P, 157, 44); trunk(P, 157, range(42, 47), 44)
    n = bus_x(P, 42, 158, 176, paved, ok_stub, 0) + bus_x(P, 46, 158, 176, paved, ok_stub, 3)
    return P

# ------------------------------------------------------------------------------------------------ Atlantis
def load_scan(path):
    import re, json
    layers = {}; leg = {}
    for l in open(path).read().split("\n"):
        m = re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$", l)
        if m: layers[int(m[1])] = (int(m[2]), int(m[3]), m[4].split("|"))
        if l.startswith("legend "): leg = {k: v.replace("minecraft:", "") for k, v in json.loads(l[7:]).items()}
    grid = {}
    for y, (x1, z1, rows) in layers.items():
        for j, r in enumerate(rows):
            for i, ch in enumerate(r): grid[(x1 + i, y, z1 + j)] = "air" if ch == "." else leg.get(ch, "?")
    return grid

def atlantis(scan="/home/jeremy/mc-bedrock/fixes/deep-atlantis/data/scan_atl_avenue.txt"):
    """main dome avenues (floor block y27 = gray_concrete edges / light_blue_concrete centre line, solid stone y24..26 below).  Console (-5,27,183), lever (-5,28,183); trunk row y26 z=183 x-5..-8;
    N-S bus x=-8 from z=184 to 218 (repeater first cell), E-W buses z=199 west (x-9..-28) and east (x-7..14) branching off the N-S bus at (-8,26,199).  Lamps only under gray_concrete edge cells, stubs only over stone."""
    G = load_scan(scan); P = Plan(27)
    ok_lamp = lambda x, z: G.get((x, 27, z)) == "gray_concrete" and G.get((x, 26, z)) == "stone"
    ok_stub = lambda x, z: G.get((x, 26, z)) == "stone" and G.get((x, 27, z)) in ("gray_concrete", "light_blue_concrete", "smooth_quartz", "prismarine_bricks")
    lever_console(P, -5, 183, "dark_prismarine")
    for x in (-6, -7, -8): P.dustcell(x, 183)
    forbid = {(-8, 199), (-8, 198), (-8, 200)}
    bus_z(P, -8, 184, 218, ok_lamp, ok_stub, 0, 9, forbid)
    bus_x(P, 199, -9, -28, ok_lamp, ok_stub, 2)
    bus_x(P, 199, -7, 14, ok_lamp, ok_stub, 5)
    return P

# ------------------------------------------------------------------------------------------------ neon letters (3x5 font)
FONT = {"D": ["110", "101", "101", "101", "110"], "E": ["111", "100", "110", "100", "111"], "P": ["111", "101", "111", "100", "100"], "H": ["101", "101", "111", "101", "101"],
        "O": ["111", "101", "101", "101", "111"], "L": ["100", "100", "100", "100", "111"], "M": ["101", "111", "111", "101", "101"]}
def word_px(word):
    px, x = [], 0
    for ch in word:
        for r, row in enumerate(FONT[ch]):
            for c, v in enumerate(row):
                if v == "1": px.append((x + c, r))
        x += 4
    return px, x - 1

def deepholm_sign():
    """'DEEP / HOLM' neon board between the two hall pillars at x=128 (z31 and z49) over the East-line platforms, facing west (arriving trains): black_concrete board in the plane x=128 (z32..48, y69..83: the train is 3.3 high on rails at y65),
    letters = ochre froglights IN the plane (3x5 font, z33..47 = 15 wide), a bulb frame of sea lanterns + light gray concrete one cell in front (x=127), hanging lanterns under the board."""
    cmds = []; X = 128; z1, z2 = 32, 48; y1, y2 = 69, 83
    cmds.append(f"fill {X} {y1} {z1} {X} {y2} {z2} black_concrete")
    for z in range(z1, z2 + 1):
        for y in (y1, y2): cmds.append(f"setblock {X - 1} {y} {z} {'sea_lantern' if z % 2 == 0 else 'light_gray_concrete'}")
    for y in range(y1 + 1, y2):
        for z in (z1, z2): cmds.append(f"setblock {X - 1} {y} {z} {'sea_lantern' if y % 2 == 0 else 'light_gray_concrete'}")
    for z in range(z1 + 3, z2 - 2, 6): cmds.append(f'setblock {X - 1} {y1 - 1} {z} lantern ["hanging"=false]') if False else None
    for word, ytop in (("DEEP", y2 - 2), ("HOLM", y2 - 8)):
        px, w = word_px(word); zs = z1 + 1 + (z2 - z1 - 1 - w) // 2
        for (c, r) in px: cmds.append(f"setblock {X} {ytop - r} {zs + c} ochre_froglight")
    return cmds

# ------------------------------------------------------------------------------------------------ lab test (the Deepholm plan on a mock floor, shifted by (ox, oz))
def shifted(P, ox, oz, oy=0):
    out = []
    for c in P.cmds:
        p = c.split(" "); p[1] = str(int(p[1]) + ox); p[2] = str(int(p[2]) + oy); p[3] = str(int(p[3]) + oz); out.append(" ".join(p))
    return out

if __name__ == "__main__":
    what, outf = sys.argv[1], sys.argv[2]
    if what == "deep": P = deepholm(); lines = P.cmds
    elif what == "deepsign": lines = deepholm_sign(); P = Plan(0)
    elif what == "atl": P = atlantis(); lines = P.cmds
    elif what == "labtest": P = deepholm(); lines = shifted(P, int(sys.argv[3]), int(sys.argv[4]))
    elif what == "labatl": P = atlantis(); lines = shifted(P, int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    else: raise SystemExit("deep|atl|labtest")
    open(outf, "w").write("\n".join(lines) + "\n")
    print(f"{what}: {len(lines)} commands, {len(P.lamps)} lamps, {len(P.reps)} repeaters, {len(P.dust)} dust cells, lever {P.lever}")
    print("lamps:", P.lamps)
