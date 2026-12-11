#!/usr/bin/env python3
"""Pier 63 fairground features (owned by the harbor-pier agent; called from boardwalk_build.build, never touches the coaster/station):
  neon_gate(sc)      the 'PIER 63' neon marquee gantry over the promenade (always lit: pearlescent/ochre froglights on black concrete, sea-lantern bulb frame)
  power_system(sc)   the switchable fair lighting: ONE lever on a pedestal at the entrance feeds a redstone bus UNDER the promenade / main pier / fair deck; every ~4 blocks a stub feeds a redstone lamp under a
                     stained-glass deck inlay (glowing deck tiles).  Everything is generated in the OFF state (lever off, dust power 0, lamps unlit), so structure placement and the first flip are consistent.
Bedrock facts (tested on a lab server, see reports/harbor-pier.md): a dust cell with ONE connection also powers the block at the opposite end ("T stub": bus -> stub dust -> lamp lights, a lamp beside a
bus line does not); a repeater's 'minecraft:cardinal_direction' names its INPUT side; a lever on top of a block powers the dust diagonal-below next to it through a glass cell.
Returns info dicts (lamps, cells, repeaters) that the lab test and the report use."""
import json, os

DECK = 65
BUS_Y = 64                                   # bus / lamps / stubs: one level under the deck
GLASS = ["light_blue", "pink", "yellow", "lime", "orange", "magenta", "cyan", "white"]
AIRISH = ("void", "air", "minecraft:air")

# ------------------------------------------------------------------------------------------------ neon letters
FONT = {"P": ["111", "1.1", "111", "1..", "1.."], "I": ["111", ".1.", ".1.", ".1.", "111"], "E": ["111", "1..", "11.", "1..", "111"],
        "R": ["111", "1.1", "11.", "1.1", "1.1"], "6": ["111", "1..", "111", "1.1", "111"], "3": ["111", "..1", "111", "..1", "111"], " ": ["..", "..", "..", "..", ".."]}

def word_cols(word):
    """list of (column, row) pixels for the word, letters separated by one blank column; returns (pixels, width)"""
    px, x = [], 0
    for ch in word:
        g = FONT[ch]
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v == "1": px.append((x + c, r))
        x += len(g[0]) + 1
    return px, x - 1

def neon_gate(sc, cx=-61, z=114, y0=70):
    """gantry over the promenade in front of the pier mouth: two 2x2 posts, lintel y0, board y0+1..y0+9, letters 5 high.  Faces north (visitors arrive from the promenade, z < 114)."""
    info = dict(cx=cx, z=z, y0=y0)
    PIER, PIER_W = word_cols("PIER")
    SIXTY, SIXTY_W = word_cols("63")
    gap = 3
    tw = PIER_W + gap + SIXTY_W
    half = tw // 2 + 3                                         # board half width
    x1, x2 = cx - half, cx + half
    info["board"] = (x1, x2)
    yb0, yb1 = y0 + 1, y0 + 9
    # posts + lintel + cornice
    for px in (x1 - 2, x2 + 1):
        sc.fill(px, 66, z - 1, px + 1, yb1 + 1, z, "light_gray_concrete")
        for yy in range(68, yb1 + 1, 4):
            sc.fill(px, yy, z - 1, px + 1, yy, z - 1, "sea_lantern")
        sc.fill(px, 66, z, px + 1, 66, z, "gray_concrete")
    sc.fill(x1 - 2, y0, z - 1, x2 + 2, y0, z, "gray_concrete")
    sc.fill(x1 - 2, yb1 + 1, z - 1, x2 + 2, yb1 + 1, z, "gray_concrete")
    # board: black concrete, frame of alternating sea lanterns (marquee bulbs, always lit)
    sc.fill(x1, yb0, z, x2, yb1, z, "black_concrete")
    for x in range(x1, x2 + 1):
        for y in (yb0, yb1):
            sc.set(x, y, z - 1, "sea_lantern" if x % 2 == 0 else "light_gray_concrete")
    for y in range(yb0, yb1 + 1):
        for x in (x1, x2):
            sc.set(x, y, z - 1, "sea_lantern" if y % 2 == 0 else "light_gray_concrete")
    # letters (pixels in the board plane z, row 0 = top); the board is lit by froglights (they glow, no wiring)
    east = cx + tw // 2                                        # the board is read from the north (facing south): the first letter is on the EAST end
    for (c, r) in PIER: sc.set(east - c, yb1 - 2 - r, z, "pearlescent_froglight")
    for (c, r) in SIXTY: sc.set(east - (PIER_W + gap + c), yb1 - 2 - r, z, "ochre_froglight")
    # small 'spot' lamps under the lintel so the board reads at night from the promenade
    for x in range(x1 + 3, x2 - 2, 6): sc.set(x, y0 - 1, z - 1, 'lantern ["hanging"=true]')
    info["letters"] = len(PIER) + len(SIXTY)
    return info

# ------------------------------------------------------------------------------------------------ the power system
def _free(sc, x, y, z, ok=AIRISH):
    n = sc.get(x, y, z).replace("minecraft:", "")
    return n in ok

class Circuit:
    """collects the cells of the bus and checks them against the scene before writing"""
    def __init__(self, sc): self.sc = sc; self.cells = {}; self.skipped = []; self.lamps = []; self.reps = []
    def put(self, x, y, z, block, ok=AIRISH + ("dirt", "stripped_spruce_log", "water", "grass_block"), tag=""):
        n = self.sc.get(x, y, z).replace("minecraft:", "")
        if n not in ok:
            self.skipped.append((x, y, z, block, n)); return False
        self.sc.set(x, y, z, block); self.cells[(x, y, z)] = (block, tag); return True

def straight(a, b):
    (x1, z1), (x2, z2) = a, b
    if x1 == x2: return [(x1, z) for z in (range(z1, z2 + 1) if z2 >= z1 else range(z1, z2 - 1, -1))]
    return [(x, z1) for x in (range(x1, x2 + 1) if x2 >= x1 else range(x1, x2 - 1, -1))]

def power_system(sc, pedestal=(-55, 111), ped_dir="S"):
    """pedestal (x,z): console block at y66 with the lever on top; D1 (dust) replaces the deck block under it, D2 is the first bus cell at z+1 (a glass window shows the cable)."""
    C = Circuit(sc); px, pz = pedestal
    info = dict(pedestal=pedestal)
    # ---- pedestal: console + lever + conduit window
    sc.set(px, DECK, pz, "air")                                                                  # re-set below by put (dust); deck block removed
    C.put(px, DECK, pz, 'redstone_wire ["redstone_signal"=0]', ok=("air", "void", "minecraft:air", "spruce_planks", "dark_oak_planks"), tag="D1")
    sc.fill(px - 1, DECK + 1, pz, px + 1, DECK + 1, pz, "gray_concrete"); sc.set(px, DECK + 1, pz, "black_concrete")
    sc.set(px, DECK + 2, pz, 'lever ["lever_direction"="up_north_south","open_bit"=false]')
    sc.set(px - 1, DECK + 2, pz, 'lantern ["hanging"=false]'); sc.set(px + 1, DECK + 2, pz, 'lantern ["hanging"=false]')
    sc.set(px, DECK, pz + 1, 'light_blue_stained_glass')                                         # window over D2 (non-opaque: the diagonal dust link needs it)
    # ---- paths (cells at BUS_Y).  D2 = first cell.
    D2 = (px, pz + 1)
    paths = {}
    paths["A_w"] = straight((px - 1, pz + 1), (-98, pz + 1))                                      # promenade, west
    paths["A_e"] = straight((px + 1, pz + 1), (-28, pz + 1))                                      # promenade, east
    bx = -60
    paths["B"] = straight((bx, pz + 2), (bx, 148))                                                # main pier + fair deck, N -> S
    paths["C_w"] = straight((bx - 1, 149), (-98, 149))                                            # fair deck, west
    paths["C_e"] = straight((bx + 1, 149), (-28, 149))                                            # fair deck, east
    JC = (bx, 149)
    # ---- signal simulation: place repeaters where the signal would run low
    val = {D2: 14}
    def run(name, start_val, direction):
        s = start_val; cells = paths[name]; out = []
        for i, c in enumerate(cells):
            v = s - 1
            if v <= 5 and i > 0 and c != (bx, pz + 1):
                C.reps.append((c, direction)); s = 15; out.append((c, "R", 15)); continue
            s = v; out.append((c, "D", v))
        return out
    seq = {}
    seq["A_w"] = run("A_w", 14, "W")
    seq["A_e"] = run("A_e", 14, "E")
    jv = dict((c, v) for c, t, v in seq["A_w"])[(bx, pz + 1)]
    seq["B"] = run("B", jv, "S")
    jcv = 15 if any(c == (bx, 148) and t == "R" for c, t, v in seq["B"]) else dict((c, v) for c, t, v in seq["B"])[(bx, 148)] - 1
    seq["C_w"] = run("C_w", jcv, "W"); seq["C_e"] = run("C_e", jcv, "E")
    repset = {c: d for c, d in C.reps}
    # ---- write the bus
    def support(x, z):
        if sc.get(x, BUS_Y - 1, z).replace("minecraft:", "") in AIRISH + ("water",): C.put(x, BUS_Y - 1, z, "stripped_spruce_log", ok=AIRISH + ("water",), tag="support")
    cellset = set()
    allcells = [D2, (bx, 149)]
    for name in paths: allcells += paths[name]
    for (x, z) in dict.fromkeys(allcells):
        cellset.add((x, z))
    def place_bus_cell(x, z):
        if (x, z) in repset:
            d = repset[(x, z)]; inp = {"E": "west", "W": "east", "S": "north", "N": "south"}[d]
            support(x, z); C.put(x, BUS_Y, z, f'unpowered_repeater ["minecraft:cardinal_direction"="{inp}","repeater_delay"=0]', tag="repeater")
        else:
            support(x, z); C.put(x, BUS_Y, z, 'redstone_wire ["redstone_signal"=0]', tag="bus")
    for (x, z) in cellset: place_bus_cell(x, z)
    # ---- stubs + lamps under glass inlays
    n = 0
    for name, cells in paths.items():
        for i, (x, z) in enumerate(cells):
            if i % 4 != 2 or (x, z) in repset or i == 0 or i == len(cells) - 1: continue
            for side in (1, -1):                                                                  # one stub + lamp on each side of the bus cell
                if name in ("A_w", "A_e", "C_w", "C_e"): sx, sz, lx, lz = x, z + side, x, z + 2 * side
                else: sx, sz, lx, lz = x + side, z, x + 2 * side, z
                # lamp + stub + glass inlay need a plain deck block above the lamp and nothing standing on it
                top = sc.get(lx, DECK, lz).replace("minecraft:", ""); above = sc.get(lx, DECK + 1, lz).replace("minecraft:", "")
                if top not in ("spruce_planks", "dark_oak_planks") or above not in AIRISH: continue
                if sc.get(sx, DECK, sz).replace("minecraft:", "") not in ("spruce_planks", "dark_oak_planks"): continue
                if (sx, sz) in cellset or (lx, lz) in cellset: continue
                if not _free(sc, sx, BUS_Y, sz, AIRISH + ("dirt", "grass_block", "water")) or not _free(sc, lx, BUS_Y, lz, AIRISH + ("dirt", "grass_block", "water")): continue
                support(sx, sz)
                C.put(sx, BUS_Y, sz, 'redstone_wire ["redstone_signal"=0]', tag="stub")
                C.put(lx, BUS_Y, lz, "redstone_lamp", ok=AIRISH + ("dirt", "grass_block", "water"), tag="lamp")
                sc.set(lx, DECK, lz, f"{GLASS[n % len(GLASS)]}_stained_glass"); C.lamps.append((lx, BUS_Y, lz)); n += 1
    info.update(lamps=C.lamps, repeaters=C.reps, skipped=C.skipped, ncells=len(C.cells), signal={k: [(c, t, v) for c, t, v in s_] for k, s_ in seq.items()})
    info["lever"] = (px, DECK + 2, pz)
    return info, C

def circuit_commands(C, info):
    """console commands that rebuild exactly the circuit cells in the live world (post-place step, off state): setblock per cell, glass inlays included"""
    cmds = []
    for (x, y, z), (blk, tag) in sorted(C.cells.items()):
        cmds.append(f"setblock {x} {y} {z} {blk}")
    return cmds

if __name__ == "__main__":
    print(__doc__)
