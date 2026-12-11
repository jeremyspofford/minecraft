#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_world.py  --  "AtlantisMetro" playground generator for the Bedrock AI bridge
======================================================================================

Generates a huge multi-zone Minecraft Bedrock world as ordered JSON batch files
(each file = a JSON array of command strings, exactly what ai-builder/bridge.js expects).

WHY IT IS NOT JUST "DUMP EVERYTHING IN queue/"
  * bridge.js sends every command of a file at once and only listens for NEW files while a
    Minecraft client is connected.  A burst of hundreds of files would flood the server (or be
    silently ignored).  So the generator writes a numbered *staging* set + manifest.json, and
    `--feed` drips them into queue/ one file at a time, waiting until the bridge has consumed
    each file (it deletes it) and then pausing, so the server never gets more than one small
    batch at a time.
  * /fill, /setblock, /structure only work in LOADED chunks.  The map is cut into 112x112 tiles;
    for every tile the feed order is   tickingarea add -> (wait for chunks) -> build -> remove.
  * /fill is capped at 32,768 blocks, so every volume is split automatically.

MAP (local coords, x east / z south, origin = north-west corner; Y is absolute)
  5 x 4 tiles of 112 blocks = 560 x 448 blocks, ground surface y=64, sky city y=180.
  Run `python3 generate_world.py --guide` for a teleport list of every zone.

USAGE
  python3 generate_world.py                    # generate + self-check -> ai-builder/staging/ (touches nothing live)
  python3 generate_world.py --feed             # drip staged batches into ai-builder/queue/ (~30 min)
  python3 generate_world.py --feed --resume    # continue an interrupted feed
  python3 generate_world.py --origin -288 -224 # world position of the map's NW corner (multiples of 16)

BEFORE YOU FEED IT TO A REAL WORLD
  1. BACK UP THE WORLD.  The first phase flattens the whole 560 x 448 area (everything in it is replaced).
  2. Start the bridge (`node bridge.js`), join as an OPERATOR and run  /connect ws://localhost:8080
     The commands run as that player, so they need cheats + operator rights.
  3. Run with --feed and leave Minecraft open.  Chunk loading time varies by machine: if tiles come out
     half-built, raise --load-wait.  --resume continues after an interruption.

WHAT VANILLA BEDROCK CANNOT DO (and what was built instead)
  * There is no drivable aircraft entity in vanilla: planes are block-built models; real flight is
    elytra + fireworks from the pilot chests (hangar, launch tower, sky port) plus the Sky Lift elevator.
  * /setblock cannot write a command block's command (Bedrock has no block NBT), so no command blocks are
    placed.  All machinery is redstone: powered rails, redstone lamps, buttons, bubble-column elevator.
  * Water-park slides are water-filled stair channels (no flowing current can be commanded reliably).

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

# ----------------------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------------------
TILE = 112                      # 7 chunks; +1 chunk margin each side = 9x9 = 81 chunks (< 100 limit)
MARGIN = 16
MAX_FILL = 32768                # Bedrock /fill volume cap
TX, TZ = 5, 4
MAP_W, MAP_D = TX * TILE, TZ * TILE
GY = 63                         # top layer of the ground (grass). Players stand on GY+1.
SKY_Y = 180                     # surface level of the floating city
MIN_Y, MAX_Y = -64, 319
PREFIX = "ab"                   # name prefix for ticking areas / structures

COLORS = ["white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
          "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"]
RAINBOW = ["red", "orange", "yellow", "lime", "light_blue", "blue", "purple"]


def concrete(c): return f"{c}_concrete"
def wool(c): return f"{c}_wool"
def glass(c=None): return "glass" if c is None else f"{c}_stained_glass"
def pane(c=None): return "glass_pane" if c is None else f"{c}_stained_glass_pane"


def st(name, **states):
    """block with states -> 'name ["k"=v,...]'"""
    if not states:
        return name
    parts = []
    for k, v in states.items():
        if isinstance(v, bool):
            v = "true" if v else "false"
        elif isinstance(v, str):
            v = f'"{v}"'
        parts.append(f'"{k}"={v}')
    return f'{name} [{",".join(parts)}]'


STAIR_DIR = {"E": 0, "W": 1, "S": 2, "N": 3}      # stair ASCENDS toward this side (verified on BDS 1.26)


def stairs(mat, asc, upside=False):
    return st(f"{mat}_stairs", weirdo_direction=STAIR_DIR[asc], upside_down_bit=upside)


def slab(mat, top=False):
    return st(f"{mat}_slab", **{"minecraft:vertical_half": "top" if top else "bottom"})


LADDER = {"N": 2, "S": 3, "W": 4, "E": 5}


def ladder(face):
    return st("ladder", facing_direction=LADDER[face])


def leaves(kind="oak"):
    return st(f"{kind}_leaves" if kind != "azalea_flowered" else "azalea_leaves_flowered", persistent_bit=True)


def log(kind="oak", axis="y"):
    return st(f"{kind}_log", pillar_axis=axis)


def pillar(axis="y", mat="quartz_pillar"):
    return st(mat, pillar_axis=axis)


def trapdoor(kind, direction=0, open_=False, top=False):
    return st(f"{kind}_trapdoor", direction=direction, open_bit=open_, upside_down_bit=top)


# rail shapes
RAIL_NS, RAIL_EW = 0, 1
RAIL_ASC = {"E": 2, "W": 3, "N": 4, "S": 5}
RAIL_CURVE = {frozenset("SE"): 6, frozenset("SW"): 7, frozenset("NW"): 8, frozenset("NE"): 9}


def rail(shape, powered=None):
    if powered is None:
        return st("rail", rail_direction=shape)
    return st("golden_rail", rail_direction=shape, rail_data_bit=powered)


DIRS = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
RIGHT_OF = {"N": "E", "E": "S", "S": "W", "W": "N"}
LEFT_OF = {v: k for k, v in RIGHT_OF.items()}


# ----------------------------------------------------------------------------------------
# Plan : ordered, tile-bucketed command recorder
# ----------------------------------------------------------------------------------------
class Plan:
    def __init__(self, ox, oz):
        assert ox % 16 == 0 and oz % 16 == 0, "origin must be chunk aligned (multiples of 16)"
        self.ox, self.oz = ox, oz
        self.tiles = defaultdict(list)          # (tx,tz) -> [command strings]
        self.zone = "setup"
        self.zone_count = Counter()
        self.tpl = {}                           # template name -> (w,h,d)
        self.entities = Counter()
        self.keepout = []                       # (x1,z1,x2,z2,label): areas no structure template may touch
        self.placed = []                        # (x1,z1,x2,z2,name): footprints of templates already placed
        self.skipped = Counter()                # decorative templates dropped because something was in the way

    # -- low level --------------------------------------------------------------------
    def _add(self, x, z, cmd):
        assert 0 <= x < MAP_W and 0 <= z < MAP_D, f"[{self.zone}] outside map: x={x} z={z} :: {cmd}"
        self.tiles[(x // TILE, z // TILE)].append(cmd)
        self.zone_count[self.zone] += 1

    def raw(self, x, z, cmd):
        self._add(x, z, cmd)

    def setblock(self, x, y, z, block):
        if y < MIN_Y or y > MAX_Y:
            return
        self._add(x, z, f"setblock {self.ox + x} {y} {self.oz + z} {block}")

    def fill(self, x1, y1, z1, x2, y2, z2, block, replace=None):
        if x1 > x2: x1, x2 = x2, x1
        if y1 > y2: y1, y2 = y2, y1
        if z1 > z2: z1, z2 = z2, z1
        y1, y2 = max(y1, MIN_Y), min(y2, MAX_Y)
        if y1 > y2:
            return
        assert 0 <= x1 and x2 < MAP_W and 0 <= z1 and z2 < MAP_D, \
            f"[{self.zone}] fill outside map {x1},{z1} -> {x2},{z2} {block}"
        for tx in range(x1 // TILE, x2 // TILE + 1):
            ax, bx = max(x1, tx * TILE), min(x2, tx * TILE + TILE - 1)
            for tz in range(z1 // TILE, z2 // TILE + 1):
                az, bz = max(z1, tz * TILE), min(z2, tz * TILE + TILE - 1)
                self._piece(ax, y1, az, bx, y2, bz, block, replace)

    def _piece(self, x1, y1, z1, x2, y2, z2, block, replace):
        dx, dy, dz = x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1
        if dx * dy * dz > MAX_FILL:
            if dy >= dx and dy >= dz:
                m = (y1 + y2) // 2
                self._piece(x1, y1, z1, x2, m, z2, block, replace)
                self._piece(x1, m + 1, z1, x2, y2, z2, block, replace)
            elif dx >= dz:
                m = (x1 + x2) // 2
                self._piece(x1, y1, z1, m, y2, z2, block, replace)
                self._piece(m + 1, y1, z1, x2, y2, z2, block, replace)
            else:
                m = (z1 + z2) // 2
                self._piece(x1, y1, z1, x2, y2, m, block, replace)
                self._piece(x1, y1, m + 1, x2, y2, z2, block, replace)
            return
        if dx * dy * dz == 1 and replace is None:
            self._add(x1, z1, f"setblock {self.ox + x1} {y1} {self.oz + z1} {block}")
            return
        cmd = f"fill {self.ox + x1} {y1} {self.oz + z1} {self.ox + x2} {y2} {self.oz + z2} {block}"
        if replace:
            cmd += f" replace {replace}"
        self._add(x1, z1, cmd)

    def shell(self, x1, y1, z1, x2, y2, z2, block, inner="air", roof=True, floor=True):
        """hollow box: walls (+floor/roof) of `block`, interior `inner` (None = leave)"""
        if x1 > x2: x1, x2 = x2, x1
        if y1 > y2: y1, y2 = y2, y1
        if z1 > z2: z1, z2 = z2, z1
        self.fill(x1, y1, z1, x2, y2, z2, block)
        if inner:
            self.fill(x1 + 1, y1 + (1 if floor else 0), z1 + 1, x2 - 1, y2 - (1 if roof else 0), z2 - 1, inner)

    def summon(self, x, y, z, entity):
        self.entities[entity] += 1
        self._add(int(x), int(z), f"summon {entity} {self.ox + x:.1f} {y} {self.oz + z:.1f}")

    def item(self, x, y, z, slot, item, count=1):
        self._add(x, z, f"replaceitem block {self.ox + x} {y} {self.oz + z} slot.container {slot} {item} {count}")

    # -- structures -------------------------------------------------------------------
    def save_template(self, name, x, y, z, w, h, d):
        self.tpl[name] = (w, h, d)
        self._add(x, z, f"structure save {PREFIX}_{name} {self.ox + x} {y} {self.oz + z} "
                        f"{self.ox + x + w - 1} {y + h - 1} {self.oz + z + d - 1} disk")

    def keep_out(self, x1, z1, x2, z2, label):
        """declare an area that structure templates (trees, houses, lamps...) must never overwrite"""
        self.keepout.append((min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2), label))

    def _footprint(self, name, x, z, rot):
        w, h, d = self.tpl[name]
        fw, fd = (d, w) if rot in (90, 270) else (w, d)
        return (x, z, x + fw - 1, z + fd - 1)

    def _clash(self, name, x, z, rot):
        r = self._footprint(name, x, z, rot)
        for a, b, c, d, label in self.keepout + self.placed:
            if r[0] <= c and a <= r[2] and r[1] <= d and b <= r[3]:
                return label
        return None

    def free(self, name, x, z, rot=0):
        """True if template `name` fits at (x,z) without touching a keep-out zone or another template"""
        return self._clash(name, x, z, rot) is None

    def decor(self, name, x, y, z, rot=0):
        """decorative template (tree, lamp, bench...): placed only if it touches nothing; skips are counted"""
        if self.free(name, x, z, rot):
            self.load_template(name, x, y, z, rot)
            return True
        self.skipped[name] += 1
        return False

    def load_template(self, name, x, y, z, rot=0, overlap_ok=False):
        """x,z = min corner of the (rotated) footprint (verified on BDS: footprint anchors at min corner;
        90_degrees is clockwise: a south-facing front turns to face west)"""
        w, h, d = self.tpl[name]
        fw, fd = (d, w) if rot in (90, 270) else (w, d)
        tx0, tz0 = (x // TILE) * TILE, (z // TILE) * TILE
        assert x + fw - 1 <= tx0 + TILE + MARGIN - 1 and z + fd - 1 <= tz0 + TILE + MARGIN - 1, \
            f"template {name} at {x},{z} sticks out of its loaded tile"
        clash = None if overlap_ok else self._clash(name, x, z, rot)
        assert clash is None, f"[{self.zone}] template {name} at ({x},{z}) would overwrite '{clash}'"
        self.placed.append(self._footprint(name, x, z, rot) + (name,))
        self._add(x, z, f"structure load {PREFIX}_{name} {self.ox + x} {y} {self.oz + z} {rot}_degrees")


# ----------------------------------------------------------------------------------------
# Canvas : sparse voxels -> greedy-merged /fill boxes (fewest commands for irregular shapes)
# ----------------------------------------------------------------------------------------
class Canvas:
    def __init__(self, plan):
        self.p = plan
        self.v = {}

    def set(self, x, y, z, b):
        self.v[(x, y, z)] = b

    def get(self, x, y, z):
        return self.v.get((x, y, z))

    def box(self, x1, y1, z1, x2, y2, z2, b):
        if x1 > x2: x1, x2 = x2, x1
        if y1 > y2: y1, y2 = y2, y1
        if z1 > z2: z1, z2 = z2, z1
        v = self.v
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                for x in range(x1, x2 + 1):
                    v[(x, y, z)] = b

    def disc(self, cx, cz, y, r, b, r_in=None):
        for z in range(int(cz - r), int(cz + r) + 1):
            dz = z - cz
            span = r * r - dz * dz + 0.25
            if span < 0:
                continue
            hx = int(math.sqrt(span))
            if r_in is None:
                for x in range(cx - hx, cx + hx + 1):
                    self.v[(x, y, z)] = b
            else:
                s2 = r_in * r_in - dz * dz + 0.25
                hi = int(math.sqrt(s2)) if s2 >= 0 else -1
                for x in range(cx - hx, cx + hx + 1):
                    if abs(x - cx) > hi:
                        self.v[(x, y, z)] = b

    def merge(self):
        rows = defaultdict(list)
        for (x, y, z), b in self.v.items():
            rows[(b, y, z)].append(x)
        rects = defaultdict(list)
        for (b, y, z), xs in rows.items():
            xs.sort()
            s = e = xs[0]
            for x in xs[1:]:
                if x == e + 1:
                    e = x
                else:
                    rects[(b, y, s, e)].append(z)
                    s = e = x
            rects[(b, y, s, e)].append(z)
        boxes = defaultdict(list)
        for (b, y, x0, x1), zs in rects.items():
            zs.sort()
            s = e = zs[0]
            for z in zs[1:]:
                if z == e + 1:
                    e = z
                else:
                    boxes[(b, x0, x1, s, e)].append(y)
                    s = e = z
            boxes[(b, x0, x1, s, e)].append(y)
        out = []
        for (b, x0, x1, z0, z1), ys in boxes.items():
            ys.sort()
            s = e = ys[0]
            for y in ys[1:]:
                if y == e + 1:
                    e = y
                else:
                    out.append((x0, s, z0, x1, e, z1, b))
                    s = e = y
            out.append((x0, s, z0, x1, e, z1, b))
        out.sort(key=lambda t: (t[1], t[2], t[0], t[6]))
        return out

    def commit(self):
        for x0, y0, z0, x1, y1, z1, b in self.merge():
            self.p.fill(x0, y0, z0, x1, y1, z1, b)
        self.v.clear()


# ----------------------------------------------------------------------------------------
# pixel font (3x5) for readable signs / runway numbers / station names
# ----------------------------------------------------------------------------------------
_FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "111101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    "-": "000000111000000", " ": "000000000000000", "!": "010010010000010",
}
_RIGHT = {"S": (1, 0, 0), "N": (-1, 0, 0), "E": (0, 0, -1), "W": (0, 0, 1), "U": (1, 0, 0)}


def text_width(s, scale=1, gap=1):
    return (len(s) * (3 + gap) - gap) * scale


def text(c, s, x, y, z, block, face="S", scale=1, gap=1):
    """Draw text on canvas c. (x,y,z) = bottom-left as seen by the viewer.
    face = direction the lettering faces (S/N/E/W wall) or 'U' (flat on ground, readable from the south)."""
    rx, ry, rz = _RIGHT[face]
    for ci, ch in enumerate(s.upper()):
        g = _FONT.get(ch, _FONT[" "])
        for r in range(5):
            for k in range(3):
                if g[r * 3 + k] != "1":
                    continue
                for sx in range(scale):
                    for sy in range(scale):
                        u = (ci * (3 + gap) + k) * scale + sx
                        vv = (4 - r) * scale + sy
                        if face == "U":
                            c.set(x + rx * u, y, z - vv, block)
                        else:
                            c.set(x + rx * u, y + vv, z + rz * u, block)
    return text_width(s, scale, gap)


# ----------------------------------------------------------------------------------------
# helpers shared by builders
# ----------------------------------------------------------------------------------------
def chance(rng, p): return rng.random() < p


def rainbow_arch(c, cx, y, cz, axis, r_out, bands=RAINBOW, thick=1):
    """vertical rainbow half-ring standing on the ground at (cx,y,cz). axis='x': arch spans along x."""
    for i, col in enumerate(bands):
        ro = r_out - i * thick
        ri = ro - thick
        for h in range(0, int(ro) + 1):
            for u in range(-int(ro), int(ro) + 1):
                d = math.hypot(u, h)
                if ri < d <= ro:
                    if axis == "x":
                        c.set(cx + u, y + h, cz, concrete(col))
                    else:
                        c.set(cx, y + h, cz + u, concrete(col))


def car(c, x, y, z, axis, color, rng):
    """tiny block car ~ 3x5. axis='x' => long side along x"""
    L, Wd = 5, 3
    if axis == "x":
        x0, z0, x1, z1 = x, z, x + L - 1, z + Wd - 1
        c.box(x0, y, z0, x1, y, z1, concrete(color))
        c.box(x0 + 1, y + 1, z0, x1 - 1, y + 1, z1, concrete(color))
        c.box(x0 + 1, y + 1, z0, x1 - 1, y + 1, z0, "glass")          # side windows
        c.box(x0 + 1, y + 1, z1, x1 - 1, y + 1, z1, "glass")
        c.box(x0 + 2, y + 2, z0, x1 - 2, y + 2, z1, concrete(color))  # roof
        for wx in (x0, x1):
            c.set(wx, y - 1 + 1, z0, "black_concrete"); c.set(wx, y, z1, "black_concrete")
        c.set(x1, y + 1, z0 + 1, "yellow_concrete"); c.set(x0, y + 1, z0 + 1, "red_concrete")
    else:
        x0, z0, x1, z1 = x, z, x + Wd - 1, z + L - 1
        c.box(x0, y, z0, x1, y, z1, concrete(color))
        c.box(x0, y + 1, z0 + 1, x1, y + 1, z1 - 1, concrete(color))
        c.box(x0, y + 1, z0 + 1, x0, y + 1, z1 - 1, "glass")
        c.box(x1, y + 1, z0 + 1, x1, y + 1, z1 - 1, "glass")
        c.box(x0, y + 2, z0 + 2, x1, y + 2, z1 - 2, concrete(color))
        c.set(x0 + 1, y + 1, z1, "yellow_concrete"); c.set(x0 + 1, y + 1, z0, "red_concrete")


def plane_model(c, x, y, z, color="white", accent="red", length=17, span=23):
    """Block-built aircraft, nose pointing EAST (+x).  (x,y,z) = nose-left-bottom reference: tail at x, nose at x+length-1.
    centre line at z. Gear sits on y (ground)."""
    nose = x + length - 1
    zc = z
    # fuselage 3 wide x 3 high
    c.box(x + 2, y + 1, zc - 1, nose - 2, y + 3, zc + 1, concrete(color))
    c.box(nose - 1, y + 1, zc - 1, nose, y + 2, zc + 1, concrete(color))            # nose cone
    c.box(nose, y + 1, zc, nose, y + 1, zc, concrete(accent))
    # cockpit glass
    c.box(nose - 6, y + 3, zc - 1, nose - 3, y + 4, zc + 1, "light_blue_stained_glass")
    c.box(nose - 6, y + 3, zc, nose - 3, y + 3, zc, "light_blue_stained_glass")
    # windows along sides
    c.box(x + 5, y + 2, zc - 1, nose - 8, y + 2, zc - 1, "glass")
    c.box(x + 5, y + 2, zc + 1, nose - 8, y + 2, zc + 1, "glass")
    # wings
    wx0, wx1 = nose - 12, nose - 7
    c.box(wx0, y + 1, zc - span // 2, wx1, y + 1, zc + span // 2, concrete(color))
    c.box(wx0, y + 1, zc - span // 2, wx1, y + 1, zc - span // 2 + 1, concrete(accent))
    c.box(wx0, y + 1, zc + span // 2 - 1, wx1, y + 1, zc + span // 2, concrete(accent))
    # tail
    c.box(x, y + 2, zc, x + 3, y + 3, zc, concrete(color))
    c.box(x, y + 4, zc, x + 2, y + 7, zc, concrete(accent))
    c.box(x, y + 2, zc - 4, x + 3, y + 2, zc + 4, concrete(color))
    # propeller + gear
    c.set(nose + 1, y + 2, zc, "iron_block")
    c.box(nose + 1, y + 1, zc, nose + 1, y + 3, zc, "iron_bars")
    c.box(nose + 1, y + 2, zc - 1, nose + 1, y + 2, zc + 1, "iron_bars")
    for gx, gz in ((nose - 3, zc - 3), (nose - 3, zc + 3), (x + 2, zc)):
        c.box(gx, y, gz, gx, y, gz, "black_concrete")
    c.box(nose - 3, y + 1, zc - 3, nose - 3, y + 1, zc - 3, "iron_bars")
    c.box(nose - 3, y + 1, zc + 3, nose - 3, y + 1, zc + 3, "iron_bars")


# ========================================================================================
# LAYOUT (local coordinates)
# ========================================================================================
RIVER_X0, RIVER_X1 = 66, 85                      # river runs N-S, ends in a delta pond at z=335
RIVER_Z1 = 335
METRO_X0, METRO_Z0 = 104, 104                    # metropolis street grid origin (outer edge of first road)
PITCH, ROAD_HALF = 56, 8                         # road centres every 56 blocks, 17 blocks wide
ROAD_X = [112 + PITCH * i for i in range(7)]     # N-S road centres 112..448
ROAD_Z = [112 + PITCH * j for j in range(5)]     # E-W road centres 112..336
HUB = (280, 224)                                 # Metro Central (grand intersection)

LAKE = (232, 350, 327, 439)                      # Atlantis lake x0,z0,x1,z1
LAKE_FLOOR = 24
DOME_C = (280, 392)
DOME_R = 30

SKY = (336, 0, 559, 111)                         # sky city tiles
AIRSTRIP = (112, 0, 335, 111)
THEME = (460, 120, 555, 330)
MAZE = (16, 348, 208, 444)
STADIUM_C = (392, 398)
WATERPARK = (464, 352, 555, 444)
VILLAGE = (2, 112, 60, 330)
HAMLET = (2, 2, 60, 104)

# road network: (centre, from, to)
EW_ROADS = [(112, 104, 456), (168, 104, 456), (224, 60, 458), (280, 104, 456), (336, 104, 456)]
NS_ROADS = [(112, 104, 344), (168, 104, 347), (224, 104, 344), (280, 75, 340),
            (336, 104, 344), (392, 104, 346), (448, 104, 447)]

TOWER_PALS = [("white_concrete", "light_blue_stained_glass"), ("light_gray_concrete", "glass"),
              ("cyan_concrete", "cyan_stained_glass"), ("purple_concrete", "magenta_stained_glass"),
              ("blue_concrete", "blue_stained_glass"), ("orange_concrete", "yellow_stained_glass"),
              ("pink_concrete", "pink_stained_glass"), ("lime_concrete", "lime_stained_glass"),
              ("gray_concrete", "light_blue_stained_glass"), ("yellow_concrete", "orange_stained_glass"),
              ("red_concrete", "orange_stained_glass"), ("magenta_concrete", "pink_stained_glass")]
PASTELS = [("white_concrete", "pink_stained_glass"), ("pink_concrete", "white_stained_glass"),
           ("light_blue_concrete", "glass"), ("yellow_concrete", "white_stained_glass"),
           ("lime_concrete", "glass"), ("magenta_concrete", "pink_stained_glass")]


def seg_minus(a, b, cuts):
    """[a,b] minus list of (lo,hi) cut intervals -> list of (lo,hi)"""
    out, cur = [], a
    for lo, hi in sorted(cuts):
        if hi < a or lo > b:
            continue
        if lo > cur:
            out.append((cur, lo - 1))
        cur = max(cur, hi + 1)
    if cur <= b:
        out.append((cur, b))
    return out


# ========================================================================================
# terraform / river
# ========================================================================================
def z_terraform(p):
    p.zone = "terraform"
    W, D = MAP_W, MAP_D
    p.fill(0, 10, 0, W - 1, GY - 4, D - 1, "stone")
    p.fill(0, GY - 3, 0, W - 1, GY - 1, D - 1, "dirt")
    p.fill(0, GY, 0, W - 1, GY, D - 1, "grass_block")
    p.fill(0, GY + 1, 0, W - 1, GY + 105, D - 1, "air")
    # sky-city airspace is cleared higher (natural peaks must not poke through the clouds)
    x0, z0, x1, z1 = SKY
    p.fill(x0, GY + 106, z0, x1, SKY_Y + 60, z1, "air")


def z_river(p):
    p.zone = "river"
    x0, x1, z1 = RIVER_X0, RIVER_X1, RIVER_Z1
    p.fill(x0, GY - 6, 0, x1, GY - 5, z1, "sand")
    p.fill(x0, GY - 4, 0, x1, GY - 1, z1, "water")
    p.fill(x0, GY, 0, x1, GY, z1, "air")                      # the water surface sits one block below the banks
    # sloped sandy banks
    p.fill(x0 - 1, GY - 5, 0, x0 - 1, GY - 1, z1, "sand")
    p.fill(x1 + 1, GY - 5, 0, x1 + 1, GY - 1, z1, "sand")
    # delta pond at the south end
    c = Canvas(p)
    cx, cz = (x0 + x1) // 2, z1 + 3
    for y, r in ((GY - 6, 6), (GY - 5, 7)):
        c.disc(cx, cz, y, r, "sand")
    for y in (GY - 4, GY - 3, GY - 2, GY - 1):
        c.disc(cx, cz, y, 7, "water")
    c.disc(cx, cz, GY, 7, "air")
    c.commit()
    p.fill(x0, GY - 4, z1, x1, GY - 1, z1 + 1, "water")
    # sparkle: sea lanterns in the riverbed (lit river at night)
    for z in range(12, z1, 24):
        p.setblock((x0 + x1) // 2, GY - 6, z, "sea_lantern")


# ========================================================================================
# roads
# ========================================================================================
def z_roads(p, rng):
    p.zone = "roads"
    A, S, Y = "black_concrete", "polished_andesite", GY
    # 1) asphalt
    for zc, a, b in EW_ROADS:
        p.fill(a, Y, zc - ROAD_HALF, b, Y, zc + ROAD_HALF, A)
    for xc, a, b in NS_ROADS:
        p.fill(xc - ROAD_HALF, Y, a, xc + ROAD_HALF, Y, b, A)
    # 2) sidewalks (skipping every crossing)
    for zc, a, b in EW_ROADS:
        cuts = [(xc - ROAD_HALF, xc + ROAD_HALF) for xc, za, zb in NS_ROADS if za <= zc <= zb and a <= xc <= b]
        for lo, hi in seg_minus(a, b, cuts):
            for dz in (-8, -7, 7, 8):
                p.fill(lo, Y, zc + dz, hi, Y, zc + dz, S)
    for xc, a, b in NS_ROADS:
        cuts = [(zc - ROAD_HALF, zc + ROAD_HALF) for zc, xa, xb in EW_ROADS if xa <= xc <= xb and a <= zc <= b]
        for lo, hi in seg_minus(a, b, cuts):
            for dx in (-8, -7, 7, 8):
                p.fill(xc + dx, Y, lo, xc + dx, Y, hi, S)
    # 3) yellow median + dashed lane lines + crosswalks
    for zc, a, b in EW_ROADS:
        cuts = [(xc - 12, xc + 12) for xc, za, zb in NS_ROADS if za <= zc <= zb and a <= xc <= b]
        for lo, hi in seg_minus(a, b, cuts):
            p.fill(lo, Y, zc, hi, Y, zc, "yellow_concrete")
            for x in range(lo + 2, hi - 3, 12):
                for dz in (-3, 3):
                    p.fill(x, Y, zc + dz, x + 3, Y, zc + dz, "white_concrete")
    for xc, a, b in NS_ROADS:
        cuts = [(zc - 12, zc + 12) for zc, xa, xb in EW_ROADS if xa <= xc <= xb and a <= zc <= b]
        for lo, hi in seg_minus(a, b, cuts):
            p.fill(xc, Y, lo, xc, Y, hi, "yellow_concrete")
            for z in range(lo + 2, hi - 3, 12):
                for dx in (-3, 3):
                    p.fill(xc + dx, Y, z, xc + dx, Y, z + 3, "white_concrete")
    for xc, za, zb in NS_ROADS:
        for zc, xa, xb in EW_ROADS:
            if not (za <= zc <= zb and xa <= xc <= xb):
                continue
            for side in (-1, 1):                                    # E-W road approaches (stripes along x)
                xs = xc + side * 10
                if xa <= xs - 1 and xs + 1 <= xb:
                    for z in range(zc - 6, zc + 7, 3):
                        p.fill(xs - 1, Y, z, xs + 1, Y, z, "white_concrete")
                zs = zc + side * 10
                if za <= zs - 1 and zs + 1 <= zb:
                    for x in range(xc - 6, xc + 7, 3):
                        p.fill(x, Y, zs - 1, x, Y, zs + 1, "white_concrete")
    # village gravel street (the highway turns into a country lane west of the bridge)
    p.fill(0, Y, 222, 58, Y, 226, "grass_path")
    p.fill(0, Y, 224, 58, Y, 224, "gravel")


def z_street_furniture(p, rng):
    """street lamps (structure template) + parked cars"""
    p.zone = "street-furniture"
    lamp_pos = []
    for zc, a, b in EW_ROADS:
        cuts = [(xc - 11, xc + 11) for xc, za, zb in NS_ROADS if za <= zc <= zb and a <= xc <= b]
        for lo, hi in seg_minus(max(a, 104), b, cuts):
            for x in range(lo + 4, hi - 3, 16):
                lamp_pos += [(x, zc - 8), (x + 8, zc + 8)]
    for xc, a, b in NS_ROADS:
        cuts = [(zc - 11, zc + 11) for zc, xa, xb in EW_ROADS if xa <= xc <= xb and a <= zc <= b]
        for lo, hi in seg_minus(a, b, cuts):
            for z in range(lo + 4, hi - 3, 16):
                lamp_pos += [(xc - 8, z), (xc + 8, z + 8)]
    for x, z in lamp_pos:
        p.decor("lamp", x, GY + 1, z)
    # parked / cruising block cars
    c = Canvas(p)
    n = 0
    for zc, a, b in EW_ROADS:
        cuts = [(xc - 14, xc + 14) for xc, za, zb in NS_ROADS if za <= zc <= zb and a <= xc <= b]
        for lo, hi in seg_minus(max(a, 110), min(b, 450), cuts):
            for _ in range(2):
                if hi - lo < 14:
                    continue
                x = rng.randint(lo, hi - 6)
                z = zc + rng.choice([-5, 2])
                car(c, x, GY + 1, z, "x", rng.choice(COLORS[:-1]), rng)
                n += 1
    for xc, a, b in NS_ROADS:
        cuts = [(zc - 14, zc + 14) for zc, xa, xb in EW_ROADS if xa <= xc <= xb and a <= zc <= b]
        for lo, hi in seg_minus(a, min(b, 340), cuts):
            for _ in range(1):
                if hi - lo < 14:
                    continue
                z = rng.randint(lo, hi - 6)
                x = xc + rng.choice([-5, 2])
                car(c, x, GY + 1, z, "z", rng.choice(COLORS[:-1]), rng)
                n += 1
    c.commit()


# ========================================================================================
# suspension bridge over the river (highway z=224)
# ========================================================================================
def z_bridge(p):
    p.zone = "bridge"
    zc = 224
    xa, xb = 62, 89                       # tower x positions
    deck = GY
    top = GY + 26
    c = Canvas(p)
    # approach + deck are already asphalt from roads; add underside girders + bridge piers
    p.fill(RIVER_X0 - 1, deck - 1, zc - 8, RIVER_X1 + 1, deck - 1, zc + 8, "iron_block")
    # towers: 2 pylons per side of road at each end, joined by cross beams
    for tx in (xa, xb):
        for zside in (zc - 11, zc + 9):
            c.box(tx - 1, GY + 1, zside, tx + 1, top, zside + 2, "stone_bricks")
        c.box(tx - 1, top - 1, zc - 11, tx + 1, top, zc + 11, "stone_bricks")
        c.box(tx - 1, GY + 14, zc - 9, tx + 1, GY + 15, zc + 9, "stone_bricks")
        c.box(tx, top + 1, zc - 10, tx, top + 3, zc - 10, "iron_bars")
        c.box(tx, top + 1, zc + 10, tx, top + 3, zc + 10, "iron_bars")
        c.set(tx, top + 4, zc - 10, "sea_lantern"); c.set(tx, top + 4, zc + 10, "sea_lantern")
    # main cables (parabola) + hangers, both sides
    xm = (xa + xb) / 2.0
    half = (xb - xa) / 2.0
    for zz in (zc - 10, zc + 10):
        for x in range(xa, xb + 1):
            t = (x - xm) / half
            y = int(round(deck + 3 + (top - deck - 3) * t * t))
            c.set(x, y, zz, "iron_bars")
            if (x - xa) % 3 == 0 and y > deck + 2:
                c.box(x, deck + 1, zz, x, y - 1, zz, "iron_bars")
        # back stays to anchor blocks
        for x in range(xa - 22, xa):
            y = int(round(deck + 1 + (top - deck - 1) * (x - (xa - 22)) / 22.0))
            c.set(x, y, zz, "iron_bars")
        for x in range(xb + 1, xb + 23):
            y = int(round(top - (top - deck - 1) * (x - xb) / 22.0))
            c.set(x, y, zz, "iron_bars")
        c.box(xa - 24, GY + 1, zz - 1, xa - 22, GY + 2, zz + 1, "stone_bricks")
        c.box(xb + 22, GY + 1, zz - 1, xb + 24, GY + 2, zz + 1, "stone_bricks")
    # railings along the deck
    for zz in (zc - 8, zc + 8):
        c.box(xa - 22, GY + 1, zz, xb + 22, GY + 1, zz, "iron_bars")
    # bridge lamps via template
    c.commit()
    for x in range(xa - 14, xb + 15, 8):
        if not (xa - 1 <= x <= xa + 1 or xb - 1 <= x <= xb + 1):
            p.decor("lamp", x, GY + 1, zc - 7)
        if not (xa - 1 <= x + 4 <= xa + 1 or xb - 1 <= x + 4 <= xb + 1):
            p.decor("lamp", x + 4, GY + 1, zc + 7)
    p.keep_out(xa - 25, zc - 12, xb + 25, zc + 12, "suspension bridge")
    # rainbow over the bridge approach
    c2 = Canvas(p)
    rainbow_arch(c2, 98, GY + 1, 224, "z", 11)
    c2.commit()


# ========================================================================================
# structure templates (built in the sky above tile 0,0, saved, then erased)
# ========================================================================================
YARD_Y = 230


def _tree(c, kind, cx, y0, cz, trunk_h, rad, leaf, logb):
    c.box(cx, y0, cz, cx, y0 + trunk_h - 1, cz, logb)
    cy = y0 + trunk_h
    for dy in range(-rad + 1, rad + 1):
        for dx in range(-rad, rad + 1):
            for dz in range(-rad, rad + 1):
                d = dx * dx + dy * dy * 1.3 + dz * dz
                if d <= rad * rad + 0.5 and not (dx == 0 and dz == 0 and dy < 0):
                    c.set(cx + dx, cy + dy, cz + dz, leaf)
    c.set(cx, cy + rad, cz, leaf)


def _house(c, x0, y0, z0, wall, trim, roof_mat, floors=1, rng=None):
    """footprint 11 (x) by 9 (z); front (door) faces SOUTH (+z). y0 = floor layer."""
    bx0, bx1, bz0, bz1 = x0 + 1, x0 + 9, z0 + 1, z0 + 7
    H = 3 * floors + 1
    c.box(bx0, y0, bz0, bx1, y0, bz1, "oak_planks")
    c.box(bx0, y0 + 1, bz0, bx1, y0 + H, bz1, wall)
    c.box(bx0 + 1, y0 + 1, bz0 + 1, bx1 - 1, y0 + H, bz1 - 1, "air")
    for fx in (bx0, bx1):
        for fz in (bz0, bz1):
            c.box(fx, y0 + 1, fz, fx, y0 + H, fz, log("oak"))
    for fl in range(1, floors):
        c.box(bx0 + 1, y0 + 3 * fl + 1, bz0 + 1, bx1 - 1, y0 + 3 * fl + 1, bz1 - 1, "oak_planks")
    # windows
    for fl in range(floors):
        wy = y0 + 2 + 3 * fl
        for wx in (bx0 + 2, bx1 - 2, (bx0 + bx1) // 2 + (0 if fl else 3), (bx0 + bx1) // 2 - (0 if fl else 3)):
            c.set(wx, wy, bz1, "glass_pane"); c.set(wx, wy, bz0, "glass_pane")
        for wz in (bz0 + 3, bz1 - 3):
            c.set(bx0, wy, wz, "glass_pane"); c.set(bx1, wy, wz, "glass_pane")
    # door (south, centre)
    dx = (bx0 + bx1) // 2
    for yy in (1, 2):
        c.set(dx, y0 + yy, bz1, "air")
    c.set(dx, y0 + 1, bz1, st("wooden_door", **{"minecraft:cardinal_direction": "south", "upper_block_bit": False, "door_hinge_bit": False, "open_bit": False}))
    c.set(dx - 1, y0 + 1, bz1 + 1, "oak_fence"); c.set(dx + 1, y0 + 1, bz1 + 1, "oak_fence")
    c.set(dx - 1, y0 + 2, bz1 + 1, "lantern") ; c.set(dx + 1, y0 + 2, bz1 + 1, "lantern")
    # gable roof (ridge along x)
    ry = y0 + H + 1
    mid = (bz0 + bz1) // 2
    for k in range(0, 5):
        zs, zn = bz0 - 1 + k, bz1 + 1 - k
        y = ry + k
        for x in range(x0, x0 + 11):
            c.set(x, y, zs, stairs(roof_mat, "N"))
            c.set(x, y, zn, stairs(roof_mat, "S"))
    for x in range(x0, x0 + 11):
        c.set(x, ry + 5, mid, slab(roof_mat))
    # gable ends fill
    for gx in (bx0, bx1):
        for k in range(1, 4):
            for zz in range(bz0 + k, bz1 - k + 1):
                c.set(gx, ry + k - 1, zz, wall)
    # interior: lantern + chest + table
    c.set(dx, y0 + H, (bz0 + bz1) // 2, "lantern")
    c.set(bx0 + 1, y0 + 1, bz0 + 1, "crafting_table")
    c.set(bx1 - 1, y0 + 1, bz0 + 1, "furnace")
    # chimney
    c.box(bx1 - 1, y0 + H + 1, bz0 + 1, bx1 - 1, y0 + H + 7, bz0 + 1, "brick_block")


def z_templates(p):
    p.zone = "templates"
    yx, yz, yy = 4, 4, YARD_Y
    yz0 = yz
    c = Canvas(p)
    xcur = yx
    rowmax = 0
    saved = []

    def save(name, w, h, d):
        nonlocal xcur, yz, rowmax
        p.save_template(name, xcur, yy, yz, w, h, d)
        saved.append((name, xcur, w, d))
        xcur += w + 2
        rowmax = max(rowmax, d)
        if xcur > 85:                                  # wrap to the next row of the yard
            xcur = yx
            yz += rowmax + 2
            rowmax = 0

    # lamp 1x7x1
    c.box(xcur, yy, yz, xcur, yy + 4, yz, "iron_bars"); c.set(xcur, yy + 5, yz, "sea_lantern"); c.set(xcur, yy + 6, yz, slab("quartz"))
    c.commit(); save("lamp", 1, 7, 1)
    # trees (all start with their trunk on y=yy; they get loaded at ground+1)
    for name, kw in (("tree_oak", dict(trunk_h=5, rad=3, leaf=leaves("oak"), logb=log("oak"))),
                     ("tree_birch", dict(trunk_h=6, rad=3, leaf=leaves("birch"), logb=log("birch"))),
                     ("tree_cherry", dict(trunk_h=5, rad=4, leaf=st("cherry_leaves", persistent_bit=True), logb=log("cherry"))),
                     ("tree_round", dict(trunk_h=3, rad=2, leaf=leaves("oak"), logb=log("oak")))):
        r = kw["rad"]
        _tree(c, name, xcur + r, yy, yz + r, kw["trunk_h"], r, kw["leaf"], kw["logb"])
        c.commit(); save(name, 2 * r + 1, kw["trunk_h"] + r + 2, 2 * r + 1)
    # pine (spruce cone)
    cx, cz = xcur + 3, yz + 3
    c.box(cx, yy, cz, cx, yy + 6, cz, log("spruce"))
    for k, r in enumerate((3, 3, 2, 2, 1, 1, 0)):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if abs(dx) + abs(dz) <= r + (1 if r > 1 else 0) and not (dx == 0 and dz == 0 and k < 6):
                    c.set(cx + dx, yy + 3 + k, cz + dz, leaves("spruce"))
    c.set(cx, yy + 10, cz, leaves("spruce"))
    c.commit(); save("tree_pine", 7, 11, 7)
    # palm
    cx, cz = xcur + 3, yz + 3
    for k in range(7):
        c.set(cx + (1 if k > 4 else 0), yy + k, cz, log("jungle"))
    top_x, top_y = cx + 1, yy + 6
    for dx, dz in ((1, 0), (2, 0), (3, 0), (-1, 0), (-2, 0), (-3, 0), (0, 1), (0, 2), (0, 3), (0, -1), (0, -2), (0, -3)):
        c.set(top_x + dx, top_y + (1 if abs(dx) + abs(dz) < 3 else 0), cz + dz, leaves("jungle"))
    c.set(top_x, top_y + 1, cz, leaves("jungle"))
    c.commit(); save("palm", 8, 9, 7)
    # bush & flower bed
    c.box(xcur, yy, yz, xcur + 2, yy + 1, yz + 2, leaves("oak")); c.set(xcur + 1, yy + 2, yz + 1, leaves("oak"))
    c.commit(); save("bush", 3, 3, 3)
    fl = ["poppy", "dandelion", "cornflower", "red_tulip", "azure_bluet", "oxeye_daisy"]
    rr = random.Random(5)
    c.box(xcur, yy, yz, xcur + 4, yy, yz + 4, "grass_block")
    for dx in range(5):
        for dz in range(5):
            c.set(xcur + dx, yy + 1, yz + dz, rr.choice(fl))
    c.commit(); save("flowerbed", 5, 2, 5)
    # houses
    rr = random.Random(7)
    for name, wall, trim, roofm, fls in (("house_a", "white_concrete", "oak", "oak", 1), ("house_b", "brick_block", "spruce", "brick", 1),
                                         ("house_c", "light_gray_concrete", "spruce", "spruce", 2), ("house_d", "yellow_concrete", "oak", "birch", 1),
                                         ("house_e", "stone_bricks", "dark_oak", "stone_brick", 2)):
        _house(c, xcur, yy, yz, wall, trim, roofm, fls, rr)
        c.commit(); save(name, 11, 12 if fls == 1 else 15, 9)
    # market stall
    for i, col in enumerate(("red", "white", "red", "white", "red")):
        c.box(xcur + i, yy + 3, yz, xcur + i, yy + 3, yz + 3, wool(col))
    for fx, fz in ((0, 0), (4, 0), (0, 3), (4, 3)):
        c.box(xcur + fx, yy, yz + fz, xcur + fx, yy + 2, yz + fz, "oak_fence")
    c.box(xcur + 1, yy, yz + 1, xcur + 3, yy, yz + 2, "oak_planks")
    c.set(xcur + 2, yy + 1, yz + 1, "melon_block"); c.set(xcur + 1, yy + 1, yz + 2, "pumpkin"); c.set(xcur + 3, yy + 1, yz + 2, "hay_block")
    c.commit(); save("stall", 5, 4, 4)
    # park bench
    c.set(xcur, yy, yz, stairs("oak", "N")); c.set(xcur + 1, yy, yz, stairs("oak", "N")); c.set(xcur + 2, yy, yz, stairs("oak", "N"))
    c.commit(); save("bench", 3, 1, 1)
    # scarecrow
    c.box(xcur + 1, yy, yz + 1, xcur + 1, yy + 2, yz + 1, "oak_fence")
    c.box(xcur, yy + 2, yz + 1, xcur + 2, yy + 2, yz + 1, "oak_fence")
    c.set(xcur + 1, yy + 3, yz + 1, "carved_pumpkin"); c.set(xcur + 1, yy + 1, yz + 1, "hay_block")
    c.commit(); save("scarecrow", 3, 4, 3)
    p.templates_saved = saved
    # erase the yard
    p.fill(yx - 1, yy - 1, yz0 - 1, 108, yy + 20, yz + rowmax + 2, "air")
    assert yz + rowmax + 2 < TILE, f"template yard overflowed tile 0,0 (z={yz})"


# ========================================================================================
# skyscrapers & city blocks
# ========================================================================================
def tower(p, x, z, w, d, floors, pal, y0=GY + 1, door="S", tier=None, pad=True, strips=False, rng=None):
    frame, gl = pal
    FH = 4
    H = floors * FH
    top = y0 + H
    p.fill(x, y0, z, x + w - 1, top, z + d - 1, frame)
    p.fill(x + 1, y0, z + 1, x + w - 2, top - 1, z + d - 2, "air")
    if strips:
        for k in range(floors):
            yy = y0 + k * FH + 1
            p.fill(x + 1, yy, z, x + w - 2, yy + 1, z, gl); p.fill(x + 1, yy, z + d - 1, x + w - 2, yy + 1, z + d - 1, gl)
            p.fill(x, yy, z + 1, x, yy + 1, z + d - 2, gl); p.fill(x + w - 1, yy, z + 1, x + w - 1, yy + 1, z + d - 2, gl)
    else:
        p.fill(x + 1, y0 + 1, z, x + w - 2, top - 1, z, gl)
        p.fill(x + 1, y0 + 1, z + d - 1, x + w - 2, top - 1, z + d - 1, gl)
        p.fill(x, y0 + 1, z + 1, x, top - 1, z + d - 2, gl)
        p.fill(x + w - 1, y0 + 1, z + 1, x + w - 1, top - 1, z + d - 2, gl)
        for xi in range(x + 1, x + w - 1, 4):
            p.fill(xi, y0 + 1, z, xi, top - 1, z, frame); p.fill(xi, y0 + 1, z + d - 1, xi, top - 1, z + d - 1, frame)
        for zi in range(z + 1, z + d - 1, 4):
            p.fill(x, y0 + 1, zi, x, top - 1, zi, frame); p.fill(x + w - 1, y0 + 1, zi, x + w - 1, top - 1, zi, frame)
    # entrance
    xm, zm = x + w // 2, z + d // 2
    if door == "S":
        p.fill(xm - 1, y0, z + d - 1, xm + 1, y0 + 2, z + d - 1, "air")
        p.fill(xm - 2, y0 + 3, z + d, xm + 2, y0 + 3, z + d + 1, slab("quartz"))
    elif door == "N":
        p.fill(xm - 1, y0, z, xm + 1, y0 + 2, z, "air")
        p.fill(xm - 2, y0 + 3, z - 2, xm + 2, y0 + 3, z - 1, slab("quartz"))
    elif door == "E":
        p.fill(x + w - 1, y0, zm - 1, x + w - 1, y0 + 2, zm + 1, "air")
        p.fill(x + w, y0 + 3, zm - 2, x + w + 1, y0 + 3, zm + 2, slab("quartz"))
    else:
        p.fill(x, y0, zm - 1, x, y0 + 2, zm + 1, "air")
        p.fill(x - 2, y0 + 3, zm - 2, x - 1, y0 + 3, zm + 2, slab("quartz"))
    # floors + invisible lighting
    for k in range(1, floors):
        p.fill(x + 1, y0 + FH * k, z + 1, x + w - 2, y0 + FH * k, z + d - 2, "polished_andesite")
    for k in range(floors):
        p.fill(x + 1, y0 + FH * k + 3, z + 1, x + w - 2, y0 + FH * k + 3, z + d - 2, st("light_block", block_light_level=12))
    # ladder up the inside of the north wall (backed by a facade pillar)
    px = x + 5
    if strips:
        p.fill(px, y0, z + 1, px, top - 1, z + 1, "stone_bricks")      # strip towers: dedicated backing column
        p.fill(px, y0, z + 2, px, top, z + 2, ladder("S"))
        p.fill(px, top, z + 1, px, top, z + 2, "air")
        p.fill(px, y0, z + 2, px, top - 1, z + 2, ladder("S"))
    else:
        p.fill(px, y0, z + 1, px, top, z + 1, ladder("S"))
        p.fill(px, top, z + 1, px, top, z + 1, ladder("S"))
    # roof edge + helipad
    p.fill(x, top + 1, z, x + w - 1, top + 1, z, frame); p.fill(x, top + 1, z + d - 1, x + w - 1, top + 1, z + d - 1, frame)
    p.fill(x, top + 1, z, x, top + 1, z + d - 1, frame); p.fill(x + w - 1, top + 1, z, x + w - 1, top + 1, z + d - 1, frame)
    if pad and w >= 15 and tier is None:
        c = Canvas(p)
        c.box(x + 3, top, z + 3, x + w - 4, top, z + d - 4, "gray_concrete")
        c.box(x + 3, top, z + 3, x + w - 4, top, z + 3, "yellow_concrete"); c.box(x + 3, top, z + d - 4, x + w - 4, top, z + d - 4, "yellow_concrete")
        c.box(x + 3, top, z + 3, x + 3, top, z + d - 4, "yellow_concrete"); c.box(x + w - 4, top, z + 3, x + w - 4, top, z + d - 4, "yellow_concrete")
        text(c, "H", xm - 1, top, zm + 2, "white_concrete", face="U", scale=2)
        for cx_, cz_ in ((x + 3, z + 3), (x + w - 4, z + 3), (x + 3, z + d - 4), (x + w - 4, z + d - 4)):
            c.set(cx_, top, cz_, "sea_lantern")
        c.commit()
        p.fill(x + w - 2, top + 2, z + d - 2, x + w - 2, top + 7, z + d - 2, "iron_bars")
        p.setblock(x + w - 2, top + 8, z + d - 2, "redstone_lamp")
        p.setblock(x + w - 2, top + 9, z + d - 2, "redstone_block")
    return top


def apartment(p, x, z, w, d, floors, rng, color):
    pal = ("brick_block" if color == "brick" else concrete(color), "glass_pane")
    return tower(p, x, z, w, d, floors, pal, strips=True, pad=False, door=rng.choice("SSNEW"))


def shop_row(p, x, z, depth_dir, rng, shops):
    """a row of colourful shops starting at x,z. depth_dir=+1 => shops extend toward +z (front faces -z)."""
    c = Canvas(p)
    cx = x
    for name, col, awn in shops:
        w, d, h = 17, 11, 6
        z0 = z if depth_dir > 0 else z - d + 1
        z1 = z0 + d - 1
        front_z = z0 if depth_dir > 0 else z1
        c.box(cx, GY + 1, z0, cx + w - 1, GY + h, z1, concrete(col))
        c.box(cx + 1, GY + 1, z0 + 1, cx + w - 2, GY + h - 1, z1 - 1, "air")
        c.box(cx + 1, GY + 1, z0, cx + w - 2, GY + 3, z0, "air") if depth_dir > 0 else c.box(cx + 1, GY + 1, z1, cx + w - 2, GY + 3, z1, "air")
        # big shop window
        c.box(cx + 1, GY + 2, front_z, cx + 6, GY + 4, front_z, "glass"); c.box(cx + 10, GY + 2, front_z, cx + w - 2, GY + 4, front_z, "glass")
        c.box(cx + 7, GY + 1, front_z, cx + 9, GY + 3, front_z, "air")
        # striped awning
        for i in range(w):
            col2 = wool(awn if i % 2 == 0 else "white")
            sz = front_z - depth_dir
            c.set(cx + i, GY + 4, sz, col2)
        # sign (text above the awning)
        tw = text_width(name)
        # inside: floor lights + counter
        c.set(cx + 3, GY + 1, z0 + 4, "chest"); c.box(cx + 2, GY + 1, (z0 + z1) // 2, cx + w - 3, GY + 1, (z0 + z1) // 2, "oak_planks")
        c.set(cx + 8, GY + h - 1, (z0 + z1) // 2, "lantern")
        # roof lights so nothing spawns inside
        c.box(cx + 1, GY + 3, z0 + 1, cx + w - 2, GY + 3, z1 - 1, st("light_block", block_light_level=12))
        # roof parapet colour band
        c.box(cx, GY + h + 1, z0, cx + w - 1, GY + h + 1, z1, wool(awn))
        cx += w + 1
    c.commit()
    # lettered signs on the front (separate canvas so that wall colour decides contrast)
    c2 = Canvas(p)
    cx = x
    for name, col, awn in shops:
        w, d = 17, 11
        z0 = z if depth_dir > 0 else z - d + 1
        z1 = z0 + d - 1
        front_z = z0 if depth_dir > 0 else z1
        tw = text_width(name)
        face = "N" if depth_dir > 0 else "S"
        # lettering sits on the wall just above the awning, facing the street
        text(c2, name, cx + ((w - tw) // 2 if face == "S" else (w - tw) // 2 + tw - 1), GY + 5, front_z + (-1 if depth_dir > 0 else 1),
             "white_concrete" if col not in ("white", "yellow", "lime", "pink", "light_gray", "light_blue", "orange") else "black_concrete", face=face)
        cx += w + 1
    c2.commit()


def park(p, x, z, rng, size=39):
    c = Canvas(p)
    cx, cz = x + size // 2, z + size // 2
    # paths
    c.box(cx - 1, GY, z, cx + 1, GY, z + size - 1, "gravel"); c.box(x, GY, cz - 1, x + size - 1, GY, cz + 1, "gravel")
    c.disc(cx, cz, GY, 7, "stone_bricks")
    c.disc(cx, cz, GY + 1, 5, "stone_bricks")
    c.disc(cx, cz, GY + 2, 4, "water")
    c.disc(cx, cz, GY + 2, 1, "quartz_block")
    for yy in range(3, 8):
        c.set(cx, GY + yy, cz, "water" if yy > 3 else "quartz_pillar")
    c.set(cx, GY + 3, cz, pillar("y"))
    # sandbox + slide playground in a corner
    sx, sz = x + 3, z + 3
    c.box(sx, GY, sz, sx + 6, GY, sz + 6, "sand"); c.box(sx, GY + 1, sz, sx + 6, GY + 1, sz, slab("oak")); c.box(sx, GY + 1, sz + 6, sx + 6, GY + 1, sz + 6, slab("oak"))
    c.box(sx, GY + 1, sz, sx, GY + 1, sz + 6, slab("oak")); c.box(sx + 6, GY + 1, sz, sx + 6, GY + 1, sz + 6, slab("oak"))
    # slide
    ux, uz = x + size - 12, z + 3
    c.box(ux, GY + 1, uz, ux + 1, GY + 7, uz, "oak_planks")
    c.box(ux, GY + 7, uz, ux + 1, GY + 7, uz + 1, "oak_planks")
    for k in range(1, 7):
        c.box(ux, GY + 7 - k, uz + 1 + k, ux + 1, GY + 7 - k, uz + 1 + k, "yellow_concrete")
        c.box(ux - 1, GY + 8 - k, uz + 1 + k, ux - 1, GY + 8 - k, uz + 1 + k, "oak_fence")
        c.box(ux + 2, GY + 8 - k, uz + 1 + k, ux + 2, GY + 8 - k, uz + 1 + k, "oak_fence")
    c.commit()
    # fixed furniture is declared as keep-out so templates never land on it
    p.keep_out(cx - 8, cz - 8, cx + 8, cz + 8, "park fountain")
    p.keep_out(cx - 2, z, cx + 2, z + size - 1, "park path"); p.keep_out(x, cz - 2, x + size - 1, cz + 2, "park path")
    p.keep_out(sx - 1, sz - 1, sx + 7, sz + 7, "sandbox"); p.keep_out(ux - 2, uz - 1, ux + 3, uz + 9, "slide")
    scatter(p, rng, x, z, size, ["tree_oak", "tree_birch", "tree_cherry", "tree_round"], 7, GY + 1)
    scatter(p, rng, x, z, size, ["flowerbed"], 3, GY)
    scatter(p, rng, x, z, size, ["bench"], 2, GY + 1)


def scatter(p, rng, x, z, size, names, count, y, tries=120):
    """drop up to `count` random templates inside the block (x,z,size) where they fit"""
    n = 0
    for _ in range(tries):
        if n >= count:
            return
        name = rng.choice(names)
        w, _, d = p.tpl[name]
        tx, tz = x + rng.randint(1, size - w - 1), z + rng.randint(1, size - d - 1)
        if p.free(name, tx, tz):
            p.load_template(name, tx, y, tz)
            n += 1


def plaza(p, x, z, rng, size=39):
    """central plaza: rainbow pavement, big fountain, clock tower"""
    c = Canvas(p)
    cx, cz = x + size // 2, z + size // 2
    for i, col in enumerate(reversed(RAINBOW)):
        c.disc(cx, cz, GY, 18 - 2 * i, concrete(col))
    c.disc(cx, cz, GY, 4, "light_gray_concrete")
    c.disc(cx, cz, GY + 1, 8, "quartz_block", r_in=6)
    c.disc(cx, cz, GY + 2, 8, "quartz_block", r_in=6)
    c.disc(cx, cz, GY + 1, 6, "water"); c.disc(cx, cz, GY + 1, 3, "quartz_block")
    for yy in range(1, 9):
        c.set(cx, GY + yy, cz, "water" if yy > 4 else "quartz_block")
    for ang in range(0, 360, 45):
        c.set(cx + int(round(7 * math.cos(math.radians(ang)))), GY + 3, cz + int(round(7 * math.sin(math.radians(ang)))), "sea_lantern")
    # clock tower in the north-west corner
    tx0, tz0 = x + 8, z + 8
    c.box(tx0, GY + 1, tz0, tx0 + 6, GY + 34, tz0 + 6, "quartz_bricks")
    c.box(tx0 + 1, GY + 1, tz0 + 1, tx0 + 5, GY + 33, tz0 + 5, "air")
    for k in range(5):
        c.box(tx0 + k, GY + 35 + k, tz0 + k, tx0 + 6 - k, GY + 35 + k, tz0 + 6 - k, "light_blue_concrete")
    c.box(tx0 + 3, GY + 40, tz0 + 3, tx0 + 3, GY + 46, tz0 + 3, "iron_bars"); c.set(tx0 + 3, GY + 47, tz0 + 3, "sea_lantern")
    for face, (fx, fz, ax) in {"S": (tx0 + 1, tz0 + 6, "x"), "N": (tx0 + 1, tz0, "x"), "E": (tx0 + 6, tz0 + 1, "z"), "W": (tx0, tz0 + 1, "z")}.items():
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx * dx + dy * dy <= 5:
                    pos = (fx + 2 + dx, GY + 28 + dy, fz) if ax == "x" else (fx, GY + 28 + dy, fz + 2 + dx)
                    c.set(*pos, "white_concrete")
        for dd in range(0, 2):
            pos = (fx + 2, GY + 28 + dd, fz) if ax == "x" else (fx, GY + 28 + dd, fz + 2)
            c.set(*pos, "black_concrete")
        pos = (fx + 2 + 1, GY + 28, fz) if ax == "x" else (fx, GY + 28, fz + 3)
        c.set(*pos, "black_concrete")
    c.box(tx0 + 3, GY + 1, tz0 + 1, tx0 + 3, GY + 34, tz0 + 1, ladder("S"))
    c.box(tx0 + 2, GY + 1, tz0 + 6, tx0 + 4, GY + 3, tz0 + 6, "air")
    c.commit()
    for k in range(0, 34, 4):
        p.setblock(tx0 + 3, GY + 1 + k + 3, tz0 + 3, st("light_block", block_light_level=12))
    # trees around the plaza (never on the fountain, the clock tower or a metro entrance strip)
    p.keep_out(cx - 9, cz - 9, cx + 9, cz + 9, "plaza fountain"); p.keep_out(tx0 - 1, tz0 - 1, tx0 + 7, tz0 + 7, "clock tower")
    scatter(p, rng, x, z, size, ["tree_cherry", "tree_oak", "tree_round"], 5, GY + 1)


def z_metro(p, rng):
    p.zone = "metropolis"
    grid = [["quad", "tower", "tower", "tower2", "tower", "quad"],
            ["shops", "tower", "plaza", "tower", "park", "tower"],
            ["park", "tower", "tower", "plaza", "shops", "tower"],
            ["quad", "park", "tower", "tower2", "tower", "shops"]]
    shop_names = [("TOYS", "pink", "red"), ("CAKE", "yellow", "pink"), ("PETS", "lime", "green"), ("ICE", "light_blue", "blue"),
                  ("BOOK", "orange", "brown"), ("PIZZA", "red", "yellow"), ("FUN", "purple", "magenta"), ("GAME", "cyan", "blue")]
    n = 0
    for j in range(4):
        for i in range(6):
            kind = grid[j][i]
            bx = ROAD_X[i] + ROAD_HALF + 1
            bz = ROAD_Z[j] + ROAD_HALF + 1
            if kind == "tower":
                w = rng.choice([21, 23, 25, 27]); d = rng.choice([21, 23, 25, 27])
                x, z = bx + (39 - w) // 2, bz + (39 - d) // 2
                fl = rng.randint(10, 22)
                door = "S" if j < 3 else "N"
                pal = rng.choice(TOWER_PALS)
                if fl >= 17:
                    t1 = tower(p, x, z, w, d, fl - 6, pal, door=door, tier=True)
                    tower(p, x + 4, z + 4, w - 8, d - 8, 6, pal, y0=t1 + 1, door="S", pad=True)
                else:
                    tower(p, x, z, w, d, fl, pal, door=door)
            elif kind == "tower2":
                for k, (dx, dz) in enumerate(((2, 2), (21, 21))):
                    pal = rng.choice(TOWER_PALS)
                    tower(p, bx + dx, bz + dz, 16, 16, rng.randint(8, 15), pal, door=rng.choice("SNEW"))
            elif kind == "quad":
                for dx, dz in ((1, 1), (22, 1), (1, 22), (22, 22)):
                    apartment(p, bx + dx, bz + dz, 16, 16, rng.randint(4, 9), rng, rng.choice(["brick", "yellow", "light_gray", "pink", "light_blue", "orange"]))
            elif kind == "shops":
                a = rng.sample(shop_names, 4)
                shop_row(p, bx + 1, bz + 1, +1, rng, a[:2])
                shop_row(p, bx + 1, bz + 38, -1, rng, a[2:])
                c = Canvas(p)
                c.box(bx, GY, bz + 13, bx + 38, GY, bz + 25, "gravel")
                c.commit()
                p.decor("stall", bx + 17, GY + 1, bz + 17)
                for tx, tz in ((bx + 5, bz + 15), (bx + 29, bz + 15), (bx + 5, bz + 20), (bx + 29, bz + 20)):
                    p.decor("tree_round", tx, GY + 1, tz)
            elif kind == "park":
                park(p, bx, bz, rng)
            elif kind == "plaza":
                plaza(p, bx, bz, rng)
            n += 1


# ========================================================================================
# villages, farms, windmill
# ========================================================================================
def farm_plot(c, x, z, crop, w=9, d=9):
    c.box(x, GY, z, x + w - 1, GY, z + d - 1, st("farmland", moisturized_amount=7))
    zm = z + d // 2
    c.box(x, GY, zm, x + w - 1, GY, zm, "water")
    for zz in range(z, z + d):
        if zz == zm:
            continue
        if crop in ("melon_block", "pumpkin"):
            for xx in range(x, x + w, 2):
                if (zz - z) % 2 == 0:
                    c.set(xx, GY + 1, zz, crop)
        else:
            c.box(x, GY + 1, zz, x + w - 1, GY + 1, zz, st(crop, growth=7))
    # low fence on three sides
    for xx in range(x - 1, x + w + 1):
        c.set(xx, GY + 1, z - 1, "oak_fence"); c.set(xx, GY + 1, z + d, "oak_fence")
    for zz in range(z, z + d):
        c.set(x - 1, GY + 1, zz, "oak_fence"); c.set(x + w, GY + 1, zz, "oak_fence")
    c.set(x + w // 2, GY + 1, z - 1, "air")                               # gate gap


def windmill(p, x, z):
    c = Canvas(p)
    for k in range(15):
        half = 4 - k // 4
        c.box(x - half, GY + 1 + k, z - half, x + half, GY + 1 + k, z + half, "cobblestone" if k % 5 else "stone_bricks")
        if k < 14:
            c.box(x - half + 1, GY + 1 + k, z - half + 1, x + half - 1, GY + 1 + k, z + half - 1, "air")
    for k in range(5):
        c.box(x - 4 + k, GY + 16 + k, z - 4 + k, x + 4 - k, GY + 16 + k, z + 4 - k, "spruce_planks")
    c.box(x - 1, GY + 1, z + 4, x + 1, GY + 3, z + 4, "air")
    c.set(x, GY + 1, z + 4, st("wooden_door", **{"minecraft:cardinal_direction": "south", "upper_block_bit": False, "door_hinge_bit": False, "open_bit": False}))
    for yy in range(GY + 2, GY + 15, 4):
        c.set(x, yy + 1, z - 4, "glass_pane"); c.set(x, yy + 1, z - 4, "glass_pane")
    c.box(x, GY + 1, z - 3, x, GY + 14, z - 3, ladder("S"))
    # blades on the south face (hub at y = GY+13)
    hy, hz = GY + 13, z + 5
    c.box(x - 1, hy - 1, hz, x + 1, hy + 1, hz, "dark_oak_planks")
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for k in range(2, 11):
            c.set(x + dx * k, hy + dy * k, hz, "oak_planks")
    for sgn in (1, -1):
        for k in range(4, 11):
            for s in (1, 2):
                c.set(x + s * sgn, hy + k * sgn, hz, "white_wool")
                c.set(x + k * sgn, hy - s * sgn, hz, "white_wool")
    c.commit()


def z_villages(p, rng):
    p.zone = "villages"
    # ---- west village: houses along a N-S gravel street, farms in the south ----
    c = Canvas(p)
    c.box(28, GY, 112, 32, GY, 330, "gravel")
    c.commit()
    kinds = ["house_a", "house_b", "house_c", "house_d", "house_e"]
    p.keep_out(26, 208, 34, 224, "village square")
    p.keep_out(3, 237, 58, 286, "farms and animal pens")
    z = 116
    while z < 196:
        for side, rot, x in (("W", 270, 17), ("E", 90, 34)):
            p.load_template(rng.choice(kinds), x, GY, z, rot)
        z += 13
    # village square: well, market stalls, trees
    c = Canvas(p)
    c.box(26, GY, 214, 34, GY, 222, "gravel")
    c.box(28, GY + 1, 216, 32, GY + 1, 220, "cobblestone"); c.box(29, GY + 1, 217, 31, GY + 1, 219, "air"); c.box(29, GY, 217, 31, GY, 219, "water")
    for fx, fz in ((28, 216), (32, 216), (28, 220), (32, 220)):
        c.box(fx, GY + 2, fz, fx, GY + 4, fz, "oak_fence")
    c.box(28, GY + 5, 216, 32, GY + 5, 220, slab("spruce"))
    c.commit()
    p.decor("stall", 20, GY + 1, 208, 0); p.decor("stall", 37, GY + 1, 208, 0)
    for (tx, tz) in ((8, 120), (10, 150), (50, 130), (50, 175), (8, 195), (52, 200)):
        p.decor(rng.choice(["tree_oak", "tree_birch", "tree_round"]), tx, GY + 1, tz)
    # farms (south of the highway lane)
    c = Canvas(p)
    crops = ["wheat", "carrots", "potatoes", "beetroot", "melon_block", "pumpkin"]
    for m in range(3):
        for k in range(5):
            farm_plot(c, 4 + 11 * k, 238 + 12 * m, crops[(k + m * 2) % len(crops)])
    c.commit()
    # animal pens + barn
    pens = [((4, 276), "cow", 4), ((24, 276), "sheep", 5), ((44, 276), "pig", 4)]
    c = Canvas(p)
    for (x, z), animal, n in pens:
        c.box(x, GY + 1, z, x + 13, GY + 1, z, "oak_fence"); c.box(x, GY + 1, z + 9, x + 13, GY + 1, z + 9, "oak_fence")
        c.box(x, GY + 1, z, x, GY + 1, z + 9, "oak_fence"); c.box(x + 13, GY + 1, z, x + 13, GY + 1, z + 9, "oak_fence")
        c.set(x + 6, GY + 1, z, "air"); c.set(x + 7, GY + 1, z, "air")
        c.box(x + 10, GY + 1, z + 7, x + 12, GY + 1, z + 8, "hay_block")
    c.commit()
    for (x, z), animal, n in pens:
        for i in range(n):
            p.summon(x + 3 + (i * 2) % 8, GY + 1, z + 3 + (i % 3) * 2, animal)
    for (x, z) in ((6, 304), (24, 304)):
        p.load_template("house_b", x, GY, z, 0)
    c = Canvas(p)
    c.commit()
    # chicken coop
    for i in range(6):
        p.summon(50 + i % 3, GY + 1, 308 + i // 3, "chicken")
    for i in range(3):
        p.summon(30 + i * 2, GY + 1, 160, "villager")
    p.summon(30, GY + 1, 218, "iron_golem")
    p.summon(27, GY + 1, 224, "villager")
    for i in range(2):
        p.summon(40 + 3 * i, GY + 1, 300, "horse")

    # ---- hamlet beside the airstrip (west of the river, tile 0,0) ----
    for z, k in zip(range(10, 98, 14), range(6)):
        p.load_template(["house_a", "house_d", "house_b"][k % 3], 20 if k % 2 == 0 else 38, GY, z, 270 if k % 2 == 0 else 90)
    c = Canvas(p)
    for k in range(2):
        farm_plot(c, 4, 12 + 12 * k, ["wheat", "carrots"][k])
    c.box(30, GY, 8, 34, GY, 100, "gravel")
    c.commit()
    windmill(p, 50, 70)
    p.keep_out(44, 64, 58, 78, "windmill"); p.keep_out(3, 11, 14, 34, "hamlet farm"); p.keep_out(8, 44, 20, 56, "hamlet pond")
    p.keep_out(29, 8, 35, 100, "hamlet street")
    for tx, tz in ((8, 60), (10, 80), (56, 20), (54, 40)):
        p.decor(rng.choice(["tree_oak", "tree_pine"]), tx, GY + 1, tz)
    for i in range(4):
        p.summon(8 + i, GY + 1, 50, "sheep")
    # picnic pond in the hamlet
    c = Canvas(p)
    c.disc(14, 50, GY, 5, "water"); c.disc(14, 50, GY - 1, 5, "sand")
    c.commit()


# ========================================================================================
# ground airfield
# ========================================================================================
def runway(p, c, x0, x1, z0, z1, y, number_l, number_r, lights=True, lit_block="sea_lantern"):
    """E-W runway between x0..x1, z0..z1 (z1-z0+1 = 16). Paints on canvas c / plan p."""
    zm = (z0 + z1) // 2
    p.fill(x0, y, z0, x1, y, z1, "black_concrete")
    p.fill(x0, y, z0 + 1, x1, y, z0 + 1, "white_concrete"); p.fill(x0, y, z1 - 1, x1, y, z1 - 1, "white_concrete")
    for x in range(x0 + 24, x1 - 30, 16):
        p.fill(x, y, zm, x + 7, y, zm, "white_concrete")
    for edge_x in (x0 + 2, x1 - 9):                                  # piano keys
        for z in range(z0 + 2, z1 - 1, 2):
            p.fill(edge_x, y, z, edge_x + 5, y, z, "white_concrete")
    text(c, number_l, x0 + 14, y, z0 + 11, "white_concrete", face="U", scale=1)
    text(c, number_r, x1 - 24, y, z0 + 11, "white_concrete", face="U", scale=1)
    if lights:
        p.fill(x0, y, z0 - 1, x1, y, z0 - 1, "gray_concrete"); p.fill(x0, y, z1 + 1, x1, y, z1 + 1, "gray_concrete")
        for x in range(x0 + 2, x1, 8):
            p.setblock(x, y, z0 - 1, lit_block); p.setblock(x, y, z1 + 1, lit_block)
        for z in range(z0, z1 + 1, 3):                                # threshold lights
            p.setblock(x0, y, z, "lime_concrete"); p.setblock(x1, y, z, "red_concrete")
        for z in range(z0, z1 + 1, 3):
            p.setblock(x0 + 1, y, z, "glowstone"); p.setblock(x1 - 1, y, z, "glowstone")


def control_tower(p, x, z, y0, rng=None):
    c = Canvas(p)
    c.box(x, y0, z, x + 8, y0 + 22, z + 8, "white_concrete")
    c.box(x + 1, y0, z + 1, x + 7, y0 + 22, z + 7, "air")
    c.box(x - 2, y0 + 23, z - 2, x + 10, y0 + 23, z + 10, "light_gray_concrete")
    c.box(x - 2, y0 + 24, z - 2, x + 10, y0 + 27, z + 10, "light_blue_stained_glass")
    c.box(x - 1, y0 + 24, z - 1, x + 9, y0 + 27, z + 9, "air")
    c.box(x - 3, y0 + 28, z - 3, x + 11, y0 + 28, z + 11, "gray_concrete")
    c.box(x + 4, y0 + 29, z + 4, x + 4, y0 + 36, z + 4, "iron_bars"); c.set(x + 4, y0 + 37, z + 4, "sea_lantern")
    c.box(x + 4, y0 + 1, z + 1, x + 4, y0 + 27, z + 1, ladder("S"))
    c.box(x + 4, y0 + 23, z + 1, x + 4, y0 + 23, z + 1, ladder("S"))
    c.box(x + 3, y0, z + 8, x + 5, y0 + 2, z + 8, "air")
    c.box(x, y0 + 5, z, x, y0 + 5, z + 8, "yellow_concrete"); c.box(x, y0 + 15, z, x, y0 + 15, z + 8, "yellow_concrete")
    c.box(x + 8, y0 + 5, z, x + 8, y0 + 5, z + 8, "yellow_concrete"); c.box(x + 8, y0 + 15, z, x + 8, y0 + 15, z + 8, "yellow_concrete")
    for yy in range(y0 + 3, y0 + 22, 4):
        c.set(x + 4, yy, z + 4, st("light_block", block_light_level=12))
    c.set(x + 4, y0 + 25, z + 4, st("light_block", block_light_level=15))
    text(c, "TOWER", x + 1, y0 + 8, z + 9, "black_concrete", face="S")
    c.commit()


def hangar(p, x, z, y0, planes=2, rng=None):
    """open-front hangar 42x31, front faces north"""
    w, d = 42, 31
    c = Canvas(p)
    c.box(x, y0, z, x + w - 1, y0, z + d - 1, "light_gray_concrete")
    xc = x + (w - 1) / 2.0
    for xx in range(x, x + w):
        t = (xx - xc) / (w / 2.0)
        h = 8 + int(round(7 * math.sqrt(max(0.0, 1 - t * t))))
        h2 = 8 + int(round(7 * math.sqrt(max(0.0, 1 - ((xx + (1 if xx < xc else -1) - xc) / (w / 2.0)) ** 2))))
        for yy in range(min(h, h2), h + 1):
            c.box(xx, y0 + yy, z, xx, y0 + yy, z + d - 1, "white_concrete" if (xx // 6) % 2 == 0 else "light_blue_concrete")
    c.box(x, y0 + 1, z, x, y0 + 8, z + d - 1, "white_concrete"); c.box(x + w - 1, y0 + 1, z, x + w - 1, y0 + 8, z + d - 1, "white_concrete")
    c.box(x + 1, y0 + 1, z + d - 1, x + w - 2, y0 + 14, z + d - 1, "white_concrete")
    for k in range(5, w - 4, 8):
        c.set(x + k, y0 + 6, z + 8, "sea_lantern") ; c.set(x + k, y0 + 6, z + 22, "sea_lantern")
    c.box(x + 1, y0 + 4, z + 1, x + w - 2, y0 + 4, z + d - 2, st("light_block", block_light_level=14))
    c.commit()
    # pilot lockers (loot for the kids): elytra, fireworks, snacks
    p.setblock(x + 3, y0 + 1, z + d - 3, "chest"); p.setblock(x + 5, y0 + 1, z + d - 3, "chest"); p.setblock(x + 7, y0 + 1, z + d - 3, "chest")
    for cx_ in (3, 5):
        p.item(x + cx_, y0 + 1, z + d - 3, 0, "elytra", 2)
        p.item(x + cx_, y0 + 1, z + d - 3, 1, "firework_rocket", 64)
        p.item(x + cx_, y0 + 1, z + d - 3, 2, "firework_rocket", 64)
    p.item(x + 7, y0 + 1, z + d - 3, 0, "golden_apple", 16)
    p.item(x + 7, y0 + 1, z + d - 3, 1, "cookie", 64)
    p.item(x + 7, y0 + 1, z + d - 3, 2, "cake", 4)
    p.item(x + 7, y0 + 1, z + d - 3, 3, "wind_charge", 16)
    p.item(x + 7, y0 + 1, z + d - 3, 4, "turtle_helmet", 1)


def z_airstrip(p, rng):
    p.zone = "airstrip"
    y = GY
    x0, x1, z0, z1 = 118, 326, 10, 25
    c = Canvas(p)
    runway(p, c, x0, x1, z0, z1, y, "09", "27")
    # taxiway + connectors + apron
    p.fill(x0, y, 31, x1, y, 35, "gray_concrete"); p.fill(x0, y, 33, x1, y, 33, "yellow_concrete")
    for cx_ in (150, 250):
        p.fill(cx_, y, z1 + 1, cx_ + 4, y, 30, "gray_concrete"); p.fill(cx_ + 2, y, z1 + 1, cx_ + 2, y, 30, "yellow_concrete")
    p.fill(126, y, 36, 262, y, 72, "gray_concrete")
    for x in range(138, 262, 40):
        p.fill(x, y, 38, x + 14, y, 38, "yellow_concrete")
        p.fill(x, y, 52, x + 14, y, 52, "yellow_concrete")
    c.commit()
    # access road from the metropolis (Central Avenue ends at the apron)
    p.fill(272, y, 72, 288, y, 74, "black_concrete")
    # parked planes (nose east)
    c = Canvas(p)
    for (px, pz, col, acc) in ((136, 46, "white", "red"), (172, 46, "yellow", "blue"), (208, 46, "light_blue", "orange"), (136, 62, "pink", "magenta")):
        plane_model(c, px, y + 1, pz, col, acc)
    plane_model(c, 122, y + 1, 17, "red", "white")
    plane_model(c, 154, y + 1, 17, "lime", "yellow")
    c.commit()
    hangar(p, 134, 72, y)
    control_tower(p, 222, 80, y + 1)
    p.keep_out(133, 71, 176, 103, "hangar"); p.keep_out(218, 77, 234, 92, "control tower"); p.keep_out(293, 41, 309, 57, "launch tower")
    # windsock
    c = Canvas(p)
    c.box(300, y + 1, 30, 300, y + 8, 30, "iron_bars")
    for k in range(4):
        c.set(301 + k, y + 8, 30, wool("orange" if k % 2 == 0 else "white"))
    c.commit()
    # elytra launch tower
    c = Canvas(p)
    tx, tz = 296, 44
    c.box(tx, y + 1, tz, tx + 8, y + 38, tz + 8, "quartz_bricks")
    c.box(tx + 1, y + 1, tz + 1, tx + 7, y + 38, tz + 7, "air")
    c.box(tx - 2, y + 39, tz - 2, tx + 10, y + 39, tz + 10, "quartz_block")
    c.box(tx - 2, y + 40, tz - 2, tx + 10, y + 40, tz - 2, "iron_bars"); c.box(tx - 2, y + 40, tz + 10, tx + 10, y + 40, tz + 10, "iron_bars")
    c.box(tx - 2, y + 40, tz - 2, tx - 2, y + 40, tz + 10, "iron_bars")
    c.box(tx + 10, y + 40, tz - 2, tx + 10, y + 40, tz + 10, "air")
    c.box(tx + 4, y + 1, tz + 1, tx + 4, y + 39, tz + 1, ladder("S"))
    c.box(tx + 4, y + 39, tz + 1, tx + 4, y + 39, tz + 1, ladder("S"))
    c.box(tx + 3, y + 1, tz + 8, tx + 5, y + 3, tz + 8, "air")
    for yy in range(y + 3, y + 38, 6):
        c.set(tx + 4, yy, tz + 4, st("light_block", block_light_level=12))
    c.set(tx + 1, y + 40, tz + 1, "chest"); c.set(tx + 1, y + 40, tz + 3, "chest")
    c.commit()
    for zz in (1, 3):
        p.item(tx + 1, y + 40, tz + zz, 0, "elytra", 2)
        p.item(tx + 1, y + 40, tz + zz, 1, "firework_rocket", 64)
        p.item(tx + 1, y + 40, tz + zz, 2, "wind_charge", 16)
    # sign on the base so kids know what it is
    c = Canvas(p)
    text(c, "FLY", tx + 3, y + 8, tz + 9, "yellow_concrete", face="S", scale=2)
    c.commit()
    # trees along the access road
    for x in (118, 180, 196, 238, 254):
        p.decor("tree_oak", x, GY + 1, 95)
    # a few animals + villagers loitering at the terminal
    for i in range(3):
        p.summon(240 + 2 * i, GY + 1, 78, "villager")


# ========================================================================================
# floating sky city
# ========================================================================================
def cloud_plate(p, c, x0, z0, x1, z1, top_y, inset_step=3, layers=6, top_block="quartz_block"):
    """a floating slab: surface at top_y, stepped inverted-pyramid underside of cloud blocks"""
    p.fill(x0, top_y, z0, x1, top_y, z1, top_block)
    for k in range(layers):
        ins = k * inset_step
        if x0 + ins > x1 - ins or z0 + ins > z1 - ins:
            break
        p.fill(x0 + ins, top_y - 1 - k, z0 + ins, x1 - ins, top_y - 1 - k, z1 - ins,
               "white_wool" if k % 2 == 0 else "light_gray_wool")


def sky_pillar(p, x, z, top_y):
    """massive stone-brick pillar centred (x,z) from the ground up to top_y"""
    c = Canvas(p)
    c.box(x - 4, GY + 1, z - 4, x + 4, top_y, z + 4, "stone_bricks")
    for k in range(0, top_y - GY, 14):
        c.box(x - 5, GY + 1 + k, z - 5, x + 5, GY + 2 + k, z + 5, "polished_andesite")
    for (a, b, hgt) in ((7, 0, 5), (6, 5, 4), (5, 9, 3)):
        c.box(x - a, GY + 1 + b, z - a, x + a, GY + 1 + b + hgt - 1, z + a, "stone_bricks")
    c.box(x - 6, top_y - 3, z - 6, x + 6, top_y, z + 6, "polished_andesite")
    c.commit()
    # lanterns spiralling up the pillar so it glows at night
    for k in range(GY + 6, top_y - 2, 12):
        p.setblock(x - 5, k, z, "sea_lantern"); p.setblock(x + 5, k, z, "sea_lantern")


def castle(p, x, z, y0):
    c = Canvas(p)
    w = 27
    c.box(x, y0, z, x + w - 1, y0 + 8, z + w - 1, "quartz_bricks")
    c.box(x + 1, y0 + 1, z + 1, x + w - 2, y0 + 8, z + w - 2, "air")
    for i in range(0, w, 2):                                         # crenellations
        for (a, b) in ((x + i, z), (x + i, z + w - 1), (x, z + i), (x + w - 1, z + i)):
            c.set(a, y0 + 9, b, "quartz_bricks")
    for (tx, tz) in ((x - 2, z - 2), (x + w - 3, z - 2), (x - 2, z + w - 3), (x + w - 3, z + w - 3)):
        c.box(tx, y0, tz, tx + 4, y0 + 15, tz + 4, "white_concrete")
        c.box(tx + 1, y0 + 1, tz + 1, tx + 3, y0 + 15, tz + 3, "air")
        for k in range(4):
            c.box(tx + k, y0 + 16 + k, tz + k, tx + 4 - k, y0 + 16 + k, tz + 4 - k, "light_blue_concrete")
        c.box(tx + 2, y0 + 20, tz + 2, tx + 2, y0 + 23, tz + 2, "iron_bars")
        c.set(tx + 2, y0 + 24, tz + 2, "pink_wool")
        c.box(tx + 2, y0 + 8, tz + 4, tx + 2, y0 + 9, tz + 4, "glass_pane")
    kx, kz = x + 8, z + 8
    c.box(kx, y0, kz, kx + 10, y0 + 22, kz + 10, "quartz_block")
    c.box(kx + 1, y0 + 1, kz + 1, kx + 9, y0 + 22, kz + 9, "air")
    for k in range(6):
        c.box(kx + k, y0 + 23 + k, kz + k, kx + 10 - k, y0 + 23 + k, kz + 10 - k, "pink_concrete")
    c.box(kx + 5, y0 + 29, kz + 5, kx + 5, y0 + 34, kz + 5, "iron_bars"); c.set(kx + 5, y0 + 35, kz + 5, "red_wool"); c.set(kx + 6, y0 + 35, kz + 5, "red_wool")
    for yy in range(y0 + 3, y0 + 22, 5):
        c.box(kx + 3, yy, kz, kx + 4, yy + 1, kz, "glass"); c.box(kx + 3, yy, kz + 10, kx + 4, yy + 1, kz + 10, "glass")
        c.set(kx + 5, yy, kz + 5, st("light_block", block_light_level=13))
    c.box(kx + 4, y0, kz + 10, kx + 6, y0 + 3, kz + 10, "air")                    # keep door
    c.box(x + 12, y0, z + w - 1, x + 14, y0 + 4, z + w - 1, "air")                # gate
    c.box(kx + 5, y0 + 1, kz + 1, kx + 5, y0 + 22, kz + 1, ladder("S"))
    c.commit()
    # courtyard flags & lamps


def z_sky(p, rng):
    p.zone = "sky-city"
    S = SKY_Y
    c = Canvas(p)
    # ---- plates ----
    isl = (360, 8, 536, 60)                           # city island
    air = (344, 66, 552, 104)                         # airfield plate
    cloud_plate(p, c, *isl, S, 3, 7, "quartz_block")
    cloud_plate(p, c, *air, S, 3, 7, "light_gray_concrete")
    # grass + paths on the island
    p.fill(isl[0] + 2, S, isl[1] + 2, isl[2] - 2, S, isl[3] - 2, "grass_block")
    ix0, iz0, ix1, iz1 = isl
    p.fill(ix0 + 2, S, 33, ix1 - 2, S, 35, "quartz_block")
    for x in range(380, 520, 28):
        p.fill(x, S, iz0 + 2, x + 2, S, iz1 - 2, "quartz_block")
    # ---- connecting walkway between island and airfield (glass sides) ----
    p.fill(444, S, iz1, 452, S, air[1], "quartz_block")
    p.fill(443, S + 1, iz1, 443, S + 2, air[1], "glass_pane"); p.fill(453, S + 1, iz1, 453, S + 2, air[1], "glass_pane")
    p.fill(444, S, iz1, 452, S, air[1], "smooth_quartz")
    # ---- pillars ----
    for (px, pz) in ((372, 20), (448, 34), (524, 20), (372, 84), (448, 76), (532, 84)):
        sky_pillar(p, px, pz, S - 7)
    # ---- railings (kept open at the runway ends so you can take off) ----
    for (x0_, z0_, x1_, z1_, open_ends) in (isl + (False,), air + (True,)):
        p.fill(x0_, S + 1, z0_, x1_, S + 1, z0_, "glass_pane"); p.fill(x0_, S + 1, z1_, x1_, S + 1, z1_, "glass_pane")
        if not open_ends:
            p.fill(x0_, S + 1, z0_, x0_, S + 1, z1_, "glass_pane"); p.fill(x1_, S + 1, z0_, x1_, S + 1, z1_, "glass_pane")
    c.commit()
    # ---- city island ----
    castle(p, 438, 14, S + 1)
    pals = PASTELS
    spots = [(370, 14, 14, 15), (392, 40, 13, 13), (416, 14, 15, 12), (480, 14, 15, 12), (500, 40, 15, 13), (470, 40, 13, 12),
             (370, 40, 14, 14), (514, 14, 14, 13)]
    for (x, z, w, d), pal in zip(spots, pals * 2):
        tower(p, x, z, w, d, rng.randint(4, 9), pal, y0=S + 1, door="S", pad=False)
    # observatory dome
    c = Canvas(p)
    cx, cz, r = 411, 50, 6
    for dy in range(0, r + 1):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                if r - 1 < d <= r:
                    c.set(cx + dx, S + 2 + dy, cz + dz, "glass")
    c.disc(cx, cz, S + 1, r, "quartz_block")
    c.commit()
    p.setblock(cx, S + 2, cz, "sea_lantern")
    # rainbow arches over the main paths
    c = Canvas(p)
    rainbow_arch(c, 394, S + 1, 34, "x", 14)
    rainbow_arch(c, 504, S + 1, 34, "x", 14)
    c.commit()
    # trees / lamps: keep clear of everything built on the island
    p.keep_out(436, 12, 466, 42, "sky castle")
    for sx_, sz_, sw_, sd_ in spots:
        p.keep_out(sx_ - 1, sz_ - 1, sx_ + sw_, sz_ + sd_ + 2, "sky tower")
    p.keep_out(404, 43, 418, 57, "observatory")
    for _ in range(26):
        tx, tz = rng.randint(364, 526), rng.randint(12, 54)
        if 436 <= tx <= 468 and 12 <= tz <= 44:
            continue
        if any(abs(tx - sx) < 17 and abs(tz - sz) < 17 for sx, sz, _, _ in spots):
            continue
        if 32 <= tz <= 37 or any(abs(tx - xx) < 3 for xx in range(380, 520, 28)):
            continue
        p.decor(rng.choice(["tree_cherry", "tree_round", "tree_birch"]), tx, S + 1, tz)
    for x in range(366, 534, 14):
        p.decor("lamp", x, S + 1, 32)
        p.decor("lamp", x, S + 1, 37)
    # ---- airfield plate ----
    c = Canvas(p)
    runway(p, c, 352, 544, 76, 91, S, "09", "27", lit_block="sea_lantern")
    c.commit()
    c = Canvas(p)
    for (px, pz, col, acc) in ((366, 98, "white", "blue"), (402, 98, "yellow", "red"), (438, 98, "lime", "purple")):
        plane_model(c, px, S + 1, pz, col, acc)
    plane_model(c, 358, S + 1, 83, "light_blue", "orange")
    c.commit()
    c = Canvas(p)
    # small terminal building on the airfield plate
    c.box(480, S + 1, 94, 520, S + 7, 103, "white_concrete")
    c.box(481, S + 1, 95, 519, S + 6, 102, "air")
    c.box(481, S + 3, 94, 519, S + 5, 94, "light_blue_stained_glass")
    c.box(497, S + 1, 94, 503, S + 3, 94, "air")
    c.box(481, S + 4, 95, 519, S + 4, 102, st("light_block", block_light_level=13))
    c.commit()
    c = Canvas(p)
    text(c, "SKY PORT", 497 - 14, S + 8, 94 - 1, "yellow_concrete", face="N", scale=1)
    c.commit()
    p.setblock(484, S + 1, 100, "chest"); p.setblock(486, S + 1, 100, "chest")
    p.item(484, S + 1, 100, 0, "elytra", 2); p.item(484, S + 1, 100, 1, "firework_rocket", 64); p.item(484, S + 1, 100, 2, "firework_rocket", 64)
    p.item(486, S + 1, 100, 0, "golden_apple", 8); p.item(486, S + 1, 100, 1, "cake", 2); p.item(486, S + 1, 100, 2, "cookie", 32)
    # soft landing zone (hay breaks falls) at the west runway end + wind sock
    c = Canvas(p)
    c.box(346, S, 78, 351, S, 89, "hay_block")
    c.box(530, S + 1, 100, 530, S + 8, 100, "iron_bars")
    for k in range(4):
        c.set(531 + k, S + 8, 100, wool("orange" if k % 2 == 0 else "white"))
    c.commit()
    # ---- puffy decorative clouds floating around ----
    c = Canvas(p)
    for (cx, cy, cz, r) in ((340, S - 12, 40, 7), (560 - 6, S + 14, 60, 6), (350, S + 22, 20, 5), (550, S - 20, 40, 8),
                            (420, S + 30, 70, 6), (470, S - 16, 110 - 4, 7), (400, S + 40, 40, 5)):
        for dx in range(-r, r + 1):
            for dy in range(-r // 2, r // 2 + 1):
                for dz in range(-r, r + 1):
                    if dx * dx + (dy * 2) ** 2 + dz * dz <= r * r:
                        px_, pz_ = cx + dx, cz + dz
                        if 0 <= px_ < MAP_W and 0 <= pz_ < MAP_D:
                            c.set(px_, cy + dy, pz_, "white_wool" if (dx + dz) % 3 else "snow")
    c.commit()
    # ---- cloud lift (bubble-column elevator from the ground to the island) ----
    lx, lz = 404, 64
    c = Canvas(p)
    c.box(lx - 1, GY + 1, lz - 1, lx + 1, S + 3, lz + 1, "glass")
    c.box(lx, GY + 1, lz, lx, S + 3, lz, "air")
    c.box(lx - 3, GY + 1, lz - 3, lx + 3, GY + 1, lz + 3, "quartz_block")
    c.box(lx, GY + 2, lz + 1, lx, GY + 3, lz + 1, "air")                           # ground doorway, 2 high
    c.commit()
    p.fill(lx, GY + 2, lz, lx, S, lz, "water")
    p.setblock(lx, GY + 1, lz, "soul_sand")
    # a closed door keeps the water column from flowing out of the doorway
    p.setblock(lx, GY + 2, lz + 1, st("wooden_door", **{"minecraft:cardinal_direction": "south", "upper_block_bit": False,
                                                       "door_hinge_bit": False, "open_bit": False}))
    p.fill(lx, S + 1, lz - 1, lx, S + 2, lz - 1, "air")                             # exit on top (north side)
    # parrots on the island, golems guarding the castle
    for i in range(6):
        p.summon(440 + 6 * i, S + 3, 40, "parrot")
    p.summon(450, S + 1, 40, "iron_golem")


# ========================================================================================
# rail path engine (used by the subway and the roller coaster)
# ========================================================================================
def rail_cells(start, d0, tokens):
    """Walk a path. start=(x,y,z) is the first cell, d0 the initial heading.
    tokens: ('F',n) n flat cells ahead; ('U',n)/('D',n) n cells rising/falling 1 per cell;
            ('R',)/('L',) turn right/left AT the current cell (it becomes the corner).
    returns (cells, final_heading)"""
    x, y, z = start
    d = d0
    cells = [(x, y, z)]
    for tok in tokens:
        k = tok[0]
        if k in "FUD":
            for _ in range(tok[1]):
                dx, dz = DIRS[d]
                x, z = x + dx, z + dz
                y += {"F": 0, "U": 1, "D": -1}[k]
                cells.append((x, y, z))
        elif k == "R":
            d = RIGHT_OF[d]
        elif k == "L":
            d = LEFT_OF[d]
    return cells, d


def _dir_between(a, b):
    dx, dz = b[0] - a[0], b[2] - a[2]
    for k, (ex, ez) in DIRS.items():
        if (dx, dz) == (ex, ez):
            return k
    raise AssertionError(f"cells not adjacent: {a} -> {b}")


def rail_shapes(cells, closed=False):
    n = len(cells)
    shapes = []
    for i, c in enumerate(cells):
        prev = cells[i - 1] if (i > 0 or closed) else None
        nxt = cells[(i + 1) % n] if (i < n - 1 or closed) else None
        din = _dir_between(prev, c) if prev else None
        dout = _dir_between(c, nxt) if nxt else None
        if din is None: din = dout
        if dout is None: dout = din
        assert (prev is None or abs(prev[1] - c[1]) <= 1) and (nxt is None or abs(nxt[1] - c[1]) <= 1), f"slope >1 at {c}"
        up_next = nxt is not None and nxt[1] == c[1] + 1
        up_prev = prev is not None and prev[1] == c[1] + 1
        assert not (up_next and up_prev), f"valley without a flat cell at {c}"
        if up_next:
            assert din == dout or prev is None, f"turn on a slope at {c}"
            shapes.append(RAIL_ASC[dout])
        elif up_prev:
            assert din == dout or nxt is None, f"turn on a slope at {c}"
            shapes.append(RAIL_ASC[OPP[din]])
        elif din != dout:
            assert prev[1] == c[1] == nxt[1], f"curve needs flat neighbours at {c}"
            shapes.append(RAIL_CURVE[frozenset((OPP[din], dout))])
        else:
            shapes.append(RAIL_NS if din in "NS" else RAIL_EW)
    return shapes


def lay_rails(c, cells, shapes, plain=(), brake=(), closed=False, src_every=6, under="stone_bricks", under_fn=None):
    """Lay a powered-rail line on canvas c.
    A powered rail passes its power on to adjacent powered rails, so EVERY straight/sloped cell is a powered rail
    (so carts never stall) and a redstone block under every `src_every`-th cell - and at every break in the
    chain - feeds the whole run.  Curves (the game has no powered curves) and `plain` cells are plain rails.
    `brake` cells are unpowered powered rails (they stop a cart) and must be isolated by plain rails."""
    n = len(cells)
    brake, plain = set(brake), set(plain)
    isplain = [(i in plain) or (shapes[i] >= 6) for i in range(n)]
    chained = [(not isplain[i]) and (i not in brake) for i in range(n)]

    def nb(i, d):
        j = i + d
        if closed:
            return j % n
        return j if 0 <= j < n else None

    for i in brake:
        for d in (-1, 1):
            j = nb(i, d)
            assert j is None or not chained[j], f"brake rail {cells[i]} would be powered by its neighbour {cells[j]}"
    for i, ((x, y, z), sh) in enumerate(zip(cells, shapes)):
        floor = under_fn(i) if under_fn else under
        if i in brake:
            c.set(x, y, z, rail(sh, False))
        elif isplain[i]:
            c.set(x, y, z, rail(sh))
        else:
            c.set(x, y, z, rail(sh, True))
            edge = any(nb(i, d) is None or not chained[nb(i, d)] for d in (-1, 1))
            if i % src_every == 0 or edge:
                floor = "redstone_block"
        c.set(x, y - 1, z, floor)


# ========================================================================================
# Atlantis (lake + glass/prismarine geodesic dome + walk-in tunnel)
# ========================================================================================
def z_atlantis(p, rng):
    p.zone = "atlantis"
    x0, z0, x1, z1 = LAKE
    fl = LAKE_FLOOR
    cx, cz = DOME_C
    R = DOME_R
    # quay + lake + lining
    p.fill(x0 - 4, GY, z0 - 4, x1 + 4, GY, z1 + 4, "stone_bricks")
    p.fill(x0, fl + 1, z0, x1, GY, z1, "water")
    p.fill(x0, fl, z0, x1, fl, z1, "sand")
    p.fill(x0 - 1, fl, z0 - 1, x0 - 1, GY, z1 + 1, "stone_bricks"); p.fill(x1 + 1, fl, z0 - 1, x1 + 1, GY, z1 + 1, "stone_bricks")
    p.fill(x0, fl, z0 - 1, x1, GY, z0 - 1, "stone_bricks"); p.fill(x0, fl, z1 + 1, x1, GY, z1 + 1, "stone_bricks")
    # quay rail + lamps
    for x in range(x0 - 4, x1 + 5, 8):
        p.decor("lamp", x, GY + 1, z0 - 4)
        p.decor("lamp", x, GY + 1, z1 + 4)
    # ---- seabed dressing ----
    c = Canvas(p)
    for _ in range(26):                                                           # prismarine / coral mounds
        mx, mz = rng.randint(x0 + 4, x1 - 4), rng.randint(z0 + 4, z1 - 4)
        if math.hypot(mx - cx, mz - cz) < R + 4:
            continue
        kind = rng.choice(["tube_coral_block", "brain_coral_block", "bubble_coral_block", "fire_coral_block", "horn_coral_block"])
        h = rng.randint(2, 4)
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                hh = h - (abs(dx) + abs(dz)) // 2
                if hh > 0:
                    c.box(mx + dx, fl + 1, mz + dz, mx + dx, fl + hh, mz + dz, kind)
    for _ in range(60):
        kx, kz = rng.randint(x0 + 2, x1 - 2), rng.randint(z0 + 2, z1 - 2)
        if math.hypot(kx - cx, kz - cz) < R + 3:
            continue
        c.box(kx, fl + 1, kz, kx, fl + rng.randint(5, 14), kz, "kelp")
    for gx in range(x0 + 6, x1 - 4, 12):
        for gz in range(z0 + 6, z1 - 4, 12):
            if math.hypot(gx - cx, gz - cz) > R + 3:
                c.set(gx, fl, gz, "sea_lantern")
    c.commit()
    # ---- dome shell (watertight band ~1.8 thick). rib pattern = latitude rings + meridian ribs ----
    cy = fl + 1
    shell = Canvas(p)
    carve = Canvas(p)
    rin = R - 1.8
    for dy in range(0, R + 1):
        for dx in range(-R - 1, R + 2):
            for dz in range(-R - 1, R + 2):
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                if d > R + 0.5:
                    continue
                if d <= rin:
                    carve.set(cx + dx, cy + dy, cz + dz, "air")
                else:
                    ang = (math.degrees(math.atan2(dz, dx)) + 360) % 360
                    lat = dy % 7 == 0
                    mer = (ang % 22.5 < (360 / (2 * math.pi * max(1.0, math.hypot(dx, dz)))) * 1.6) and dy < R - 3
                    shell.set(cx + dx, cy + dy, cz + dz, "dark_prismarine" if (lat or mer) else ("glass" if (dx + dz + dy) % 9 else "light_blue_stained_glass"))
    shell.commit()
    carve.commit()
    # dome floor + palace plaza
    c = Canvas(p)
    c.disc(cx, cz, fl, R - 1, "prismarine_bricks")
    c.disc(cx, cz, fl, R - 3, "prismarine_bricks")
    for i, (rad, blk) in enumerate(((12, "dark_prismarine"), (10, "prismarine"), (8, "smooth_quartz"))):
        c.disc(cx, cz, fl, rad, blk)
    for ang in range(0, 360, 30):
        c.set(cx + int(round(14 * math.cos(math.radians(ang)))), fl, cz + int(round(14 * math.sin(math.radians(ang)))), "sea_lantern")
    # streets (4 spokes of smooth quartz)
    c.box(cx - 1, fl, cz - R + 3, cx + 1, fl, cz - 12, "smooth_quartz"); c.box(cx - 1, fl, cz + 12, cx + 1, fl, cz + R - 3, "smooth_quartz")
    c.box(cx - R + 3, fl, cz - 1, cx - 12, fl, cz + 1, "smooth_quartz"); c.box(cx + 12, fl, cz - 1, cx + R - 3, fl, cz + 1, "smooth_quartz")
    c.commit()
    # palace (prismarine tiered temple, gold trims)
    c = Canvas(p)
    px, pz, y = cx - 6, cz - 6, fl + 1
    c.box(px - 2, y, pz - 2, px + 14, y + 1, pz + 14, "prismarine_bricks")
    c.box(px, y + 2, pz, px + 12, y + 14, pz + 12, "prismarine_bricks")
    c.box(px + 1, y + 2, pz + 1, px + 11, y + 13, pz + 11, "air")
    c.box(px - 1, y + 15, pz - 1, px + 13, y + 15, pz + 13, "dark_prismarine")
    for k in range(6):
        c.box(px + 1 + k, y + 16 + k, pz + 1 + k, px + 11 - k, y + 16 + k, pz + 11 - k, "dark_prismarine" if k % 2 == 0 else "prismarine_bricks")
    c.box(px + 6, y + 22, pz + 6, px + 6, y + 25, pz + 6, "gold_block"); c.set(px + 6, y + 26, pz + 6, "sea_lantern")
    for dx in (0, 12):
        for dz in (0, 12):
            c.box(px + dx, y + 2, pz + dz, px + dx, y + 14, pz + dz, "gold_block")
    for yy in range(y + 4, y + 12, 4):
        for xx in (px + 3, px + 8):
            c.box(xx, yy, pz, xx + 1, yy + 2, pz, "sea_lantern"); c.box(xx, yy, pz + 12, xx + 1, yy + 2, pz + 12, "sea_lantern")
        c.set(px + 6, yy, pz + 6, st("light_block", block_light_level=14))
    c.box(px + 5, y + 2, pz, px + 7, y + 5, pz, "air")                            # door (north)
    c.box(px + 5, y + 2, pz + 12, px + 7, y + 5, pz + 12, "air")                  # door (south)
    c.box(px + 6, y + 2, pz + 6, px + 6, y + 2, pz + 6, "gold_block")
    c.set(px + 4, y + 2, pz + 8, "chest"); c.set(px + 8, y + 2, pz + 8, "chest"); c.set(px + 6, y + 2, pz + 9, "chest")
    c.commit()
    p.item(px + 4, y + 2, pz + 8, 0, "diamond", 32); p.item(px + 4, y + 2, pz + 8, 1, "emerald", 32); p.item(px + 4, y + 2, pz + 8, 2, "gold_ingot", 64)
    p.item(px + 8, y + 2, pz + 8, 0, "trident", 1); p.item(px + 8, y + 2, pz + 8, 1, "turtle_helmet", 1); p.item(px + 8, y + 2, pz + 8, 2, "golden_apple", 16)
    p.item(px + 6, y + 2, pz + 9, 0, "totem_of_undying", 1); p.item(px + 6, y + 2, pz + 9, 1, "cake", 4); p.item(px + 6, y + 2, pz + 9, 2, "cookie", 64)
    # round huts around the ring road
    c = Canvas(p)
    for k, ang in enumerate(range(15, 360, 45)):
        hx, hz = cx + int(round(21 * math.cos(math.radians(ang)))), cz + int(round(21 * math.sin(math.radians(ang))))
        col = ["light_blue", "cyan", "pink", "lime", "yellow", "purple", "orange", "white"][k % 8]
        for dy in range(0, 6):
            for dx in range(-5, 6):
                for dz in range(-5, 6):
                    d = math.sqrt(dx * dx + dy * dy * 1.2 + dz * dz)
                    if 4.0 < d <= 5.0:
                        c.set(hx + dx, fl + 1 + dy, hz + dz, concrete(col) if dy < 5 else "sea_lantern")
                    elif d <= 4.0 and dy >= 0:
                        c.set(hx + dx, fl + 1 + dy, hz + dz, "air")
        c.disc(hx, hz, fl, 5, "prismarine")
        for dyy in (1, 2):                                                       # round window + door facing the palace
            c.set(hx + (-1 if hx > cx else 1) * 0, fl + 1, hz, "air")
    c.commit()
    # garden patches inside the dome
    for gx, gz in ((cx - 20, cz - 6), (cx + 17, cz + 12), (cx - 8, cz + 22)):
        p.decor("flowerbed", gx, fl + 1, gz)
    for tx, tz in ((cx + 16, cz - 16), (cx - 20, cz + 12)):
        p.decor("tree_cherry", tx, fl + 1, tz)
    # ---- walk-in entrance: stairs down the east side of the lake, a lit tube across the lake floor, a door into the dome ----
    sx, zs0 = x1 + 8, z0 - 4                         # staircase column and its top (street level)
    n_steps = GY - fl                                # stairs descend from y=GY to the lake floor
    zt = zs0 + n_steps - 1                           # z where the stairs reach the floor
    p.keep_out(sx - 4, zs0 - 1, sx + 4, zt + 1, "atlantis stairs")
    c = Canvas(p)
    for k in range(n_steps):
        y, z = GY - k, zs0 + k
        c.box(sx - 2, y, z, sx + 2, y, z, stairs("stone_brick", "N"))
        c.box(sx - 2, y + 1, z, sx + 2, y + 4, z, "air")
        c.box(sx - 3, y, z, sx - 3, y + 4, z, "stone_bricks"); c.box(sx + 3, y, z, sx + 3, y + 4, z, "stone_bricks")
        c.box(sx - 2, y + 5, z, sx + 2, y + 5, z, "stone_bricks")
        if k % 4 == 0:
            c.set(sx - 2, y + 4, z, "sea_lantern")
        if k % 4 == 2:
            c.set(sx + 2, y + 4, z, "sea_lantern")
    c.box(sx - 3, GY + 1, zs0, sx - 3, GY + 6, zs0, "stone_bricks"); c.box(sx + 3, GY + 1, zs0, sx + 3, GY + 6, zs0, "stone_bricks")
    c.box(sx - 3, GY + 7, zs0, sx + 3, GY + 7, zs0, "stone_bricks")
    c.commit()
    # tube along the lake floor, west to the dome (lined with prismarine, lit, with glass windows onto the lake)
    x_edge = cx + int(math.sqrt(R * R - (zt - cz) ** 2))
    c = Canvas(p)
    c.box(x_edge, fl, zt - 3, sx + 3, fl + 5, zt + 3, "prismarine_bricks")
    c.box(x_edge, fl + 1, zt - 2, sx + 2, fl + 4, zt + 2, "air")
    for x in range(x_edge, sx, 4):
        c.set(x, fl + 4, zt - 2, "sea_lantern"); c.set(x, fl + 4, zt + 2, "sea_lantern")
    for x in range(x_edge + 3, sx - 2, 6):
        c.box(x, fl + 2, zt - 3, x + 2, fl + 3, zt - 3, "glass"); c.box(x, fl + 2, zt + 3, x + 2, fl + 3, zt + 3, "glass")
    c.commit()
    p.fill(x_edge - 6, fl + 1, zt - 2, x_edge + 1, fl + 4, zt + 2, "air")            # doorway through the dome shell
    # billboard over the entrance, readable from the city road to the north
    c = Canvas(p)
    c.box(sx - 16, GY + 1, zs0, sx - 16, GY + 14, zs0, "stone_bricks"); c.box(sx + 16, GY + 1, zs0, sx + 16, GY + 14, zs0, "stone_bricks")
    c.box(sx - 16, GY + 8, zs0, sx + 16, GY + 14, zs0, "black_concrete")
    text(c, "ATLANTIS", sx + text_width("ATLANTIS", 1) // 2, GY + 9, zs0 - 1, "cyan_concrete", face="N", scale=1)
    c.commit()
    p.atlantis_info = dict(door=(sx, zs0), stairs_bottom=(sx, zt), edge=x_edge)
    # marine life outside the dome
    for kind, n in (("cod", 14), ("salmon", 10), ("tropicalfish", 14), ("squid", 5), ("dolphin", 3), ("turtle", 2)):
        for _ in range(n):
            if kind == "turtle":                                   # turtles sit on the sandy bottom near the west wall
                p.summon(rng.randint(x0 + 3, x0 + 12), fl + 1, rng.randint(z0 + 3, z1 - 3), kind)
            else:
                p.summon(rng.randint(x0 + 3, x1 - 3), rng.randint(fl + 6, GY - 6), rng.randint(z0 + 3, z1 - 3), kind)
    for i in range(4):
        p.summon(x0 + 14 + 18 * i, GY, z0 + 8, "boat")


# ========================================================================================
# subway
# ========================================================================================
SUB_Y = 44                       # floor block level; rails at SUB_Y+1; interior up to SUB_Y+5


def tunnel_cells(c, cells, shapes, lat_axis, halls=()):
    """carve a 7-wide x 5-high stone-brick tunnel around a rail path (walkable stairs beside the rails on slopes).
    Cells inside a station hall are skipped - the hall already provides floor, walls and air - but the cells in
    the hall's end wall are carved, which opens the doorway the tunnel enters through."""
    for i, (x, y, z) in enumerate(cells):
        if any(h[0] <= x <= h[1] and h[2] <= z <= h[3] for h in halls):
            continue
        sh = shapes[i]
        along_x = lat_axis == "z"           # tunnel runs along x, lateral is z
        for lat in range(-4, 5):
            gx, gz = (x, z + lat) if along_x else (x + lat, z)
            wall = abs(lat) == 4
            if wall:
                c.box(gx, y - 1, gz, gx, y + 5, gz, "stone_bricks")
            else:
                c.set(gx, y - 1, gz, "stone_bricks")
                c.box(gx, y, gz, gx, y + 4, gz, "air")
                c.set(gx, y + 5, gz, "stone_bricks")
        if sh in RAIL_ASC.values():                                  # slope: walkable stairs either side of the rails
            asc = [k for k, v in RAIL_ASC.items() if v == sh][0]
            for lat in (-3, -2, -1, 1, 2, 3):
                gx, gz = (x, z + lat) if along_x else (x + lat, z)
                c.set(gx, y, gz, stairs("stone_brick", asc))
        if i % 8 == 4:
            for lat in (-2, 2):
                gx, gz = (x, z + lat) if along_x else (x + lat, z)
                c.set(gx, y + 5, gz, "sea_lantern")


def terminal(c, cell, heading, pedestal_side):
    """end-of-line: bumper block ahead, unpowered golden brake rail, button pedestal beside it.
    cell = (x,y,z) of the brake rail, heading = direction a departing cart travels (away from the bumper)"""
    x, y, z = cell
    bx, bz = DIRS[OPP[heading]]
    c.set(x + bx, y, z + bz, "stone_bricks"); c.set(x + bx, y + 1, z + bz, "stone_bricks")
    px, pz = DIRS[pedestal_side]
    c.set(x + px, y, z + pz, "stone_bricks")
    c.set(x + px, y + 1, z + pz, st("stone_button", facing_direction=1))


def station(p, name, color, cx, cz, length_axis, y, length=26, width=13, ceil=7):
    """lit station hall (redstone lamps over redstone blocks) with a colour band + name"""
    c = Canvas(p)
    if length_axis == "x":
        x0, x1, z0, z1 = cx - length // 2, cx + length // 2, cz - width // 2, cz + width // 2
    else:
        x0, x1, z0, z1 = cx - width // 2, cx + width // 2, cz - length // 2, cz + length // 2
    c.box(x0 - 1, y - 1, z0 - 1, x1 + 1, y + ceil + 1, z1 + 1, "stone_bricks")
    c.box(x0, y - 1, z0, x1, y - 1, z1, "smooth_quartz")
    c.box(x0, y, z0, x1, y + ceil, z1, "air")
    # colour band + ceiling lamp lines
    if length_axis == "x":
        c.box(x0, y + 2, z0 - 1, x1, y + 2, z0 - 1, concrete(color)); c.box(x0, y + 2, z1 + 1, x1, y + 2, z1 + 1, concrete(color))
        for zz in (cz - 4, cz + 4):
            c.box(x0 + 1, y + ceil + 1, zz, x1 - 1, y + ceil + 1, zz, "redstone_lamp")
            c.box(x0 + 1, y + ceil + 2, zz, x1 - 1, y + ceil + 2, zz, "redstone_block")
        for xx in range(x0 + 3, x1, 6):                              # support pillars + benches
            c.box(xx, y, z0, xx, y + ceil, z0, pillar("y")); c.box(xx, y, z1, xx, y + ceil, z1, pillar("y"))
            c.set(xx + 1, y, z0 + 1, stairs("quartz", "S")); c.set(xx + 1, y, z1 - 1, stairs("quartz", "N"))
    else:
        c.box(x0 - 1, y + 2, z0, x0 - 1, y + 2, z1, concrete(color)); c.box(x1 + 1, y + 2, z0, x1 + 1, y + 2, z1, concrete(color))
        for xx in (cx - 4, cx + 4):
            c.box(xx, y + ceil + 1, z0 + 1, xx, y + ceil + 1, z1 - 1, "redstone_lamp")
            c.box(xx, y + ceil + 2, z0 + 1, xx, y + ceil + 2, z1 - 1, "redstone_block")
        for zz in range(z0 + 3, z1, 6):
            c.box(x0, y, zz, x0, y + ceil, zz, pillar("y")); c.box(x1, y, zz, x1, y + ceil, zz, pillar("y"))
            c.set(x0 + 1, y, zz + 1, stairs("quartz", "E")); c.set(x1 - 1, y, zz + 1, stairs("quartz", "W"))
    # the station name, lettered into the long wall facing the platform (hall is made long enough to fit it)
    tw = text_width(name)
    assert tw + 4 <= length, f"station hall for {name} is too short for its sign ({length} < {tw + 4})"
    if length_axis == "x":
        text(c, name, cx - tw // 2, y + 3, z0 - 1, concrete(color), face="S")
    else:
        text(c, name, x0 - 1, y + 3, cz + tw // 2, concrete(color), face="E")
    c.commit()
    return (x0, x1, z0, z1)


# street-level staircases down to the tunnels: (x, z, axis, direction, label, colour)
ENTRANCES = [(291, 252, "z", -1, "METRO", "yellow"),        # SE corner of Metro Central, lands in the hub hall
             (270, 195, "z", +1, "METRO", "yellow"),        # NW corner
             (50, 200, "z", +1, "VILLAGE", "lime"),         # lands inside the hall (z 218..230)
             (508, 200, "z", +1, "FUN PARK", "magenta")]


def entrance_rect(x, z, along, sign, *_):
    n = GY - (SUB_Y + 1)
    if along == "z":
        return (x - 3, min(z, z + sign * n), x + 3, max(z, z + sign * n))
    return (min(x, x + sign * n), z - 3, max(x, x + sign * n), z + 3)


def stair_entrance(p, x, z, along, sign=1, name="METRO", color="yellow"):
    """3-wide staircase from street level (y=GY) down to the tunnel floor level.
    along='z': runs along z starting at (x,z) going in direction sign (+1 south / -1 north)"""
    c = Canvas(p)
    steps = GY - (SUB_Y + 1)
    d = "N" if (along == "z" and sign > 0) else "S" if along == "z" else "W" if sign > 0 else "E"
    for k in range(steps + 1):
        y = GY - k
        if along == "z":
            zz = z + sign * k
            c.box(x - 1, y, zz, x + 1, y, zz, stairs("stone_brick", d))
            c.box(x - 1, y + 1, zz, x + 1, y + 4, zz, "air")
            c.box(x - 2, y, zz, x - 2, y + 4, zz, "stone_bricks"); c.box(x + 2, y, zz, x + 2, y + 4, zz, "stone_bricks")
            c.box(x - 1, y + 5, zz, x + 1, y + 5, zz, "stone_bricks")
            if k % 5 == 3:
                c.set(x - 1, y + 4, zz, "sea_lantern")
        else:
            xx = x + sign * k
            c.box(xx, y, z - 1, xx, y, z + 1, stairs("stone_brick", d))
            c.box(xx, y + 1, z - 1, xx, y + 4, z + 1, "air")
            c.box(xx, y, z - 2, xx, y + 4, z - 2, "stone_bricks"); c.box(xx, y, z + 2, xx, y + 4, z + 2, "stone_bricks")
            c.box(xx, y + 5, z - 1, xx, y + 5, z + 1, "stone_bricks")
            if k % 5 == 3:
                c.set(xx, y + 4, z - 1, "sea_lantern")
    # portal at the street end
    if along == "z":
        c.box(x - 2, GY + 1, z, x - 2, GY + 5, z, "quartz_pillar"); c.box(x + 2, GY + 1, z, x + 2, GY + 5, z, "quartz_pillar")
        c.box(x - 2, GY + 6, z, x + 2, GY + 6, z, concrete(color))
    else:
        c.box(x, GY + 1, z - 2, x, GY + 5, z - 2, "quartz_pillar"); c.box(x, GY + 1, z + 2, x, GY + 5, z + 2, "quartz_pillar")
        c.box(x, GY + 6, z - 2, x, GY + 6, z + 2, concrete(color))
    c.commit()


def z_subway(p, rng):
    p.zone = "subway"
    Y = SUB_Y + 1
    hx, hz = HUB
    # 1) station halls first: tunnels are cut through their end walls afterwards, and rails are laid last
    halls = [station(p, "METRO", "yellow", hx, hz, "x", SUB_Y + 1, length=27, width=27, ceil=7),
             station(p, "VILLAGE", "lime", 44, 224, "x", SUB_Y + 1, length=33, width=13),
             station(p, "FUN PARK", "magenta", 508, 224, "x", SUB_Y + 1, length=35, width=13),
             station(p, "ATLANTIS", "cyan", hx, 382, "z", 15, length=35, width=13, ceil=6)]
    # 2) the three lines
    w_cells, _ = rail_cells((48, Y, 224), "E", [("F", 222)])                 # Village <-> Metro Central, x 48..270
    e_cells, _ = rail_cells((290, Y, 224), "E", [("F", 214)])                # Metro Central <-> Fun Park, x 290..504
    s_cells, _ = rail_cells((hx, Y, 232), "S", [("F", 68), ("D", 30), ("F", 58)])   # Metro Central -> ramp -> Atlantis, y 45 -> 15
    lines = [(w_cells, "z"), (e_cells, "z"), (s_cells, "x")]
    c = Canvas(p)
    for cells, axis in lines:
        tunnel_cells(c, cells, rail_shapes(cells), axis, halls)
    c.commit()
    # 3) rails last, so nothing carved afterwards can delete them; then the end-of-line terminals
    c = Canvas(p)
    for cells, axis in lines:
        n = len(cells)
        lay_rails(c, cells, rail_shapes(cells), brake={0, n - 1}, plain={1, n - 2})
    for cells, head_out, side in ((w_cells, "E", "S"), (e_cells, "E", "S"), (s_cells, "S", "E")):
        back = {"E": "W", "S": "N"}[head_out]
        terminal(c, cells[0], head_out, side)           # first cell: carts depart heading `head_out`
        terminal(c, cells[-1], back, side)              # last cell: carts depart heading back
    c.commit()
    # ---------------- Atlantis station stairs up into the dome ----------------
    c = Canvas(p)
    for k in range(10):
        x = hx + 11 + k
        y = 15 + k
        c.box(x, y, 378, x, y, 382, stairs("stone_brick", "E"))
        c.box(x, y + 1, 378, x, y + 5, 382, "air")
        c.box(x, y, 377, x, y + 5, 377, "stone_bricks"); c.box(x, y, 383, x, y + 5, 383, "stone_bricks")
        c.box(x, y + 6, 378, x, y + 6, 382, "stone_bricks")
        if k % 3 == 1:
            c.set(x, y + 5, 380, "sea_lantern")
    c.commit()
    c = Canvas(p)
    c.box(hx + 7, 14, 376, hx + 11, 14, 384, "smooth_quartz")
    c.box(hx + 6, 15, 378, hx + 10, 20, 382, "air")                                   # doorway out of the station hall
    c.commit()
    # ---------------- entrances at street level ----------------
    for ent in ENTRANCES:
        stair_entrance(p, *ent)
    # ---------------- carts (one per line end, centred on the brake rail) ----------------
    for cells in (w_cells, e_cells):
        for end in (0, -1):
            x, y, z = cells[end]
            p.summon(x + 0.5, y + 0.1, z + 0.5, "minecart")
    x, y, z = s_cells[0]
    p.summon(x + 0.5, y + 0.1, z + 0.5, "minecart")


# ========================================================================================
# theme park + roller coaster
# ========================================================================================
COASTER = dict(xa=492, xb=540, zn=140, zs=322)


def coaster_path():
    """Closed clockwise circuit.  Returns (cells, y0).  The LAST cell is corner A; the cell before it is the
    foot of the final drop = the station brake rail.  Every leg must return to base height y0."""
    k = COASTER
    y0 = GY + 2
    L_N = k["zs"] - k["zn"] - 1          # cells strictly between the two corners of a north/south leg
    L_E = k["xb"] - k["xa"] - 1          # ... of an east/west leg

    def leg(profile, length):
        used = sum(n for _, n in profile)
        assert used <= length - 1, f"coaster leg profile too long: {used} > {length - 1}"
        assert sum(n for kd, n in profile if kd == "U") == sum(n for kd, n in profile if kd == "D"), "leg does not return to base height"
        return [("F", length - 1 - used)] + profile       # flat run first, features after

    north = leg([("U", 30), ("F", 3), ("D", 30), ("F", 4), ("U", 14), ("F", 3), ("D", 14), ("F", 5),
                 ("U", 9), ("F", 2), ("D", 9), ("F", 4), ("U", 7), ("F", 2), ("D", 7)], L_N)
    east = leg([("F", 5), ("U", 5), ("F", 2), ("D", 5), ("F", 4), ("U", 5), ("F", 2), ("D", 5)], L_E)
    south = leg([("U", 22), ("F", 3), ("D", 22), ("F", 5), ("U", 12), ("F", 2), ("D", 12), ("F", 4),
                 ("U", 8), ("F", 2), ("D", 8), ("F", 3), ("U", 6), ("F", 2), ("D", 6)], L_N)
    west = leg([("F", 4), ("U", 5), ("F", 2), ("D", 5), ("F", 4), ("U", 6), ("F", 2), ("D", 6)], L_E)

    def run(start, d, toks):
        cs, _ = rail_cells(start, d, toks)
        assert cs[-1][1] == y0, f"leg from {start} ends at y={cs[-1][1]}, expected {y0}"
        return cs

    cells = run((k["xa"], y0, k["zs"] - 1), "N", north)
    cells.append((k["xa"], y0, k["zn"]))                                   # corner B
    cells += run((k["xa"] + 1, y0, k["zn"]), "E", east)
    cells.append((k["xb"], y0, k["zn"]))                                   # corner C
    cells += run((k["xb"], y0, k["zn"] + 1), "S", south)
    cells.append((k["xb"], y0, k["zs"]))                                   # corner D
    cells += run((k["xb"] - 1, y0, k["zs"]), "W", west)
    cells.append((k["xa"], y0, k["zs"]))                                   # corner A
    return cells, y0


def z_theme_park(p, rng):
    p.zone = "theme-park"
    x0, z0, x1, z1 = THEME
    # plaza paving + gate
    c = Canvas(p)
    c.box(x0, GY, 210, x0 + 24, GY, 238, "light_gray_concrete")
    for i, col in enumerate(RAINBOW):
        if i % 2 == 0:
            c.box(x0, GY, 210 + i * 4, x0 + 24, GY, 211 + i * 4, concrete(col))
    # path spine through the park
    c.box(x0 + 24, GY, 222, x1 - 4, GY, 226, "light_gray_concrete")
    c.box(500, GY, 150, 504, GY, 310, "light_gray_concrete")
    rainbow_arch(c, x0 + 6, GY + 1, 224, "z", 14)
    c.commit()
    # perimeter fence
    p.fill(x0, GY + 1, z0, x1, GY + 1, z0, "iron_bars"); p.fill(x0, GY + 1, z1, x1, GY + 1, z1, "iron_bars")
    p.fill(x1, GY + 1, z0, x1, GY + 1, z1, "iron_bars")
    p.fill(x0, GY + 1, z0, x0, GY + 1, 208, "iron_bars"); p.fill(x0, GY + 1, 240, x0, GY + 1, z1, "iron_bars")

    # ---- roller coaster ----
    cells, y0 = coaster_path()
    assert len(set(cells)) == len(cells), "coaster path overlaps itself"
    shapes = rail_shapes(cells, closed=True)
    n = len(cells)
    # station = the last descending cell on the west leg (cell n-2: the one before corner A)
    st_i = n - 2
    assert cells[st_i][1] == y0 and cells[st_i - 1][1] == y0 + 1, "station must sit at the foot of a descent"
    c = Canvas(p)
    lay_rails(c, cells, shapes, plain={st_i - 1}, brake={st_i}, closed=True, under_fn=lambda i: concrete(RAINBOW[(i // 10) % 7]))
    # supports: quartz pillars every 6 cells wherever the track is more than 3 above ground
    for i in range(0, n, 6):
        x, y, z = cells[i]
        if y - 1 > GY + 3:
            c.box(x, GY + 1, z, x, y - 2, z, "quartz_pillar")
            if i % 12 == 0:
                c.set(x, y - 2, z, "sea_lantern")
    c.commit()
    # button pedestal for the station brake (south side of the west leg)
    sx, sy, sz = cells[st_i]
    p.setblock(sx, sy, sz + 1, "stone_bricks")
    p.setblock(sx, sy + 1, sz + 1, st("stone_button", facing_direction=1))
    # boarding platform + canopy + sign
    c = Canvas(p)
    c.box(sx - 4, GY, sz + 1, sx + 12, GY, sz + 5, "smooth_quartz")
    for xx in range(sx - 4, sx + 13, 4):
        c.box(xx, GY + 1, sz + 5, xx, GY + 5, sz + 5, "quartz_pillar")
    c.box(sx - 4, GY + 6, sz + 1, sx + 12, GY + 6, sz + 5, "pink_concrete")
    text(c, "RAINBOW RACER", sx - 4, GY + 7, sz + 5, "yellow_concrete", face="S", scale=1)
    c.commit()
    for off in (0, -1):
        x, y, z = cells[st_i + off]
        p.summon(x + 0.0, y + 0.1, z, "minecart")
    p.coaster_info = dict(station=cells[st_i], n=n)

    # ---- ferris wheel (axis along x) ----
    wx, wy, wz, R = 520, GY + 25, 160, 20
    c = Canvas(p)
    for ang in range(0, 360, 2):
        rr = R
        y = wy + int(round(rr * math.sin(math.radians(ang)))); z = wz + int(round(rr * math.cos(math.radians(ang))))
        c.set(wx, y, z, "iron_block"); c.set(wx + 1, y, z, "iron_block")
    for k in range(12):
        ang = math.radians(k * 30)
        for r_ in range(1, R):
            c.set(wx, wy + int(round(r_ * math.sin(ang))), wz + int(round(r_ * math.cos(ang))), "iron_bars")
        gy_ = wy + int(round(R * math.sin(ang))) - 3
        gz_ = wz + int(round(R * math.cos(ang)))
        col = COLORS[(k * 3) % 15]
        c.box(wx - 1, gy_, gz_ - 1, wx + 2, gy_ + 2, gz_ + 1, concrete(col))
        c.box(wx, gy_ + 1, gz_ - 1, wx + 1, gy_ + 1, gz_ + 1, "glass")
        c.set(wx, gy_ + 3, gz_, "iron_bars"); c.set(wx + 1, gy_ + 3, gz_, "iron_bars")
    c.box(wx - 1, wy - 1, wz - 1, wx + 2, wy + 1, wz + 1, "quartz_block")
    for sx_ in (wx - 3, wx + 4):                                   # A-frame legs
        for k in range(wy - GY):
            frac = k / float(wy - GY)
            off = int(round(10 * (1 - frac)))
            c.set(sx_, GY + 1 + k, wz - off, "quartz_block"); c.set(sx_, GY + 1 + k, wz + off, "quartz_block")
        c.set(sx_, wy, wz, "quartz_block")
    c.box(wx - 3, wy, wz, wx + 4, wy, wz, "quartz_block")
    c.commit()
    for k in range(0, 360, 45):
        p.setblock(wx, wy + int(round((R + 1) * math.sin(math.radians(k)))), wz + int(round((R + 1) * math.cos(math.radians(k)))), "sea_lantern")
    # ---- carousel ----
    cx, cz = 482, 190
    c = Canvas(p)
    c.disc(cx, cz, GY + 1, 9, "quartz_block"); c.disc(cx, cz, GY + 1, 2, "gold_block")
    for k, ang in enumerate(range(0, 360, 45)):
        px_, pz_ = cx + int(round(6 * math.cos(math.radians(ang)))), cz + int(round(6 * math.sin(math.radians(ang))))
        c.box(px_, GY + 2, pz_, px_, GY + 6, pz_, "iron_bars")
        c.box(px_, GY + 2, pz_, px_, GY + 3, pz_, wool(["white", "pink", "light_blue", "yellow"][k % 4]))
        if k % 2 == 0:
            c.set(px_, GY + 4, pz_, "gold_block")
    c.box(cx, GY + 2, cz, cx, GY + 8, cz, "gold_block")
    for k in range(2):
        c.disc(cx, cz, GY + 7 + k, 10 - k * 2, wool("red") if k == 0 else wool("white"))
    for k, r_ in enumerate((6, 4, 2)):
        c.disc(cx, cz, GY + 9 + k, r_, wool(["pink", "red", "yellow"][k]))
    c.set(cx, GY + 12, cz, "sea_lantern")
    c.commit()
    # ---- drop tower ----
    dx_, dz_ = 482, 280
    c = Canvas(p)
    c.box(dx_ - 1, GY + 1, dz_ - 1, dx_ + 1, GY + 46, dz_ + 1, "quartz_pillar")
    for ox, oz in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        c.box(dx_ + ox, GY + 1, dz_ + oz, dx_ + ox, GY + 46, dz_ + oz, "iron_bars")
    c.box(dx_ - 3, GY + 40, dz_ - 3, dx_ + 3, GY + 40, dz_ + 3, "red_concrete"); c.box(dx_ - 2, GY + 41, dz_ - 2, dx_ + 2, GY + 41, dz_ + 2, "light_gray_concrete")
    for ox, oz in ((-3, -3), (3, -3), (-3, 3), (3, 3), (0, -3), (0, 3), (-3, 0), (3, 0)):
        c.set(dx_ + ox, GY + 41, dz_ + oz, stairs("quartz", "N" if oz > 0 else "S"))
    c.box(dx_ - 3, GY + 47, dz_ - 3, dx_ + 3, GY + 47, dz_ + 3, "red_concrete"); c.set(dx_, GY + 48, dz_, "sea_lantern")
    for yy in range(GY + 6, GY + 46, 8):
        c.set(dx_ + 2, yy, dz_, "sea_lantern")
    c.commit()
    # ---- bumper car arena ----
    bx, bz = 512, 262
    c = Canvas(p)
    for i in range(18):
        c.box(bx, GY, bz + i, bx + 20, GY, bz + i, concrete(["light_blue", "white"][i % 2]))
    c.box(bx - 1, GY + 1, bz - 1, bx + 21, GY + 2, bz - 1, "quartz_block"); c.box(bx - 1, GY + 1, bz + 18, bx + 21, GY + 2, bz + 18, "quartz_block")
    c.box(bx - 1, GY + 1, bz - 1, bx - 1, GY + 2, bz + 18, "quartz_block"); c.box(bx + 21, GY + 1, bz - 1, bx + 21, GY + 2, bz + 18, "quartz_block")
    c.box(bx + 9, GY + 1, bz - 1, bx + 11, GY + 2, bz - 1, "air")
    for i, col in enumerate(("red", "yellow", "lime", "pink", "orange", "purple")):
        car(c, bx + 2 + (i % 3) * 6, GY + 1, bz + 3 + (i // 3) * 8, "x", col, rng)
    c.commit()
    # ---- everything above is fixed furniture: keep stalls, lamps and trees off it ----
    for (x, y, z) in cells:
        p.keep_out(x - 1, z - 1, x + 1, z + 1, "coaster track")
    p.keep_out(wx - 4, wz - R - 2, wx + 5, wz + R + 2, "ferris wheel")
    p.keep_out(cx - 11, cz - 11, cx + 11, cz + 11, "carousel")
    p.keep_out(dx_ - 4, dz_ - 4, dx_ + 4, dz_ + 4, "drop tower")
    p.keep_out(bx - 2, bz - 2, bx + 22, bz + 19, "bumper cars")
    p.keep_out(sx - 5, sz, sx + 13, sz + 7, "coaster station")
    p.keep_out(x0, 207, x0 + 24, 241, "gate plaza")
    # ---- food stalls, lamps, trees ----
    for (sx_, sz_) in ((470, 250), (462, 192), (474, 150), (474, 262), (506, 300), (529, 205), (529, 245)):
        p.decor("stall", sx_, GY + 1, sz_)
    for x_ in range(470, 552, 12):
        for z_ in (132, 238, 256, 318):
            p.decor("lamp", x_, GY + 1, z_)
    for (tx, tz) in ((470, 130), (545, 130), (470, 320), (548, 320), (515, 215), (528, 285), (476, 300)):
        p.decor(rng.choice(["tree_cherry", "tree_round", "tree_birch"]), tx, GY + 1, tz)
    # sign over the gate
    c = Canvas(p)
    tw = text_width("FUN PARK", 2)
    c.box(x0 + 5, GY + 1, 207, x0 + 5, GY + 14, 207, "quartz_pillar"); c.box(x0 + 5, GY + 1, 241, x0 + 5, GY + 14, 241, "quartz_pillar")
    c.box(x0 + 5, GY + 15, 207, x0 + 5, GY + 22, 241, "magenta_concrete")
    text(c, "FUN PARK", x0 + 4, GY + 16, 224 + tw // 2, "yellow_concrete", face="W", scale=2)
    c.commit()


# ========================================================================================
# hedge maze
# ========================================================================================
def z_maze(p, rng):
    p.zone = "maze"
    x0, z0, x1, z1 = MAZE
    COLS, ROWS, P = 48, 24, 4
    assert x1 - x0 + 1 == COLS * P + 1 and z1 - z0 + 1 == ROWS * P + 1
    H = 5
    # --- perfect maze (iterative backtracker) ---
    open_e = set()                       # ((c,r),(c2,r2)) passages
    seen = {(0, 11)}
    stack = [(0, 11)]
    while stack:
        c_, r_ = stack[-1]
        nb = [(c_ + dc, r_ + dr) for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= c_ + dc < COLS and 0 <= r_ + dr < ROWS and (c_ + dc, r_ + dr) not in seen]
        if not nb:
            stack.pop(); continue
        n_ = rng.choice(nb)
        seen.add(n_)
        open_e.add(frozenset(((c_, r_), n_)))
        stack.append(n_)
    adj = defaultdict(list)
    for e in open_e:
        a, b = tuple(e)
        adj[a].append(b); adj[b].append(a)

    def bfs(src):
        dist = {src: 0}
        q = [src]
        for u in q:
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1; q.append(v)
        return dist

    start = (0, 11)
    mid_c, mid_r = COLS // 2, ROWS // 2
    # centre room = 3x3 cells opened up
    room = [(mid_c + dc, mid_r + dr) for dc in (-1, 0, 1) for dr in (-1, 0, 1)]
    for a in room:
        for dc, dr in ((1, 0), (0, 1)):
            b = (a[0] + dc, a[1] + dr)
            if b in room:
                open_e.add(frozenset((a, b)))
    adj = defaultdict(list)
    for e in open_e:
        a, b = tuple(e)
        adj[a].append(b); adj[b].append(a)
    d_start = bfs(start)
    d_mid = bfs((mid_c, mid_r))
    # secret shortcuts: closed walls whose two sides are far apart along the maze path (flowering-azalea walls)
    secrets = []
    cand = []
    for c_ in range(COLS):
        for r_ in range(ROWS):
            for dc, dr in ((1, 0), (0, 1)):
                b = (c_ + dc, r_ + dr)
                a = (c_, r_)
                if b[0] < COLS and b[1] < ROWS and frozenset((a, b)) not in open_e:
                    cand.append((abs(d_mid[a] - d_mid[b]) + abs(d_start[a] - d_start[b]) * 0.2, a, b))
    cand.sort(reverse=True)
    used = []
    for score, a, b in cand:
        if all(abs(a[0] - u[0]) + abs(a[1] - u[1]) > 12 for u in used) and len(secrets) < 7:
            secrets.append((a, b)); used.append(a)
    # --- build: solid hedge block, then carve ---
    p.fill(x0, GY + 1, z0, x1, GY + H, z1, leaves("oak"))
    # stone border wall (taller) + gate
    for (a, b, c_, d_) in ((x0, z0, x1, z0), (x0, z1, x1, z1), (x0, z0, x0, z1), (x1, z0, x1, z1)):
        p.fill(a, GY + 1, b, c_, GY + 7, d_, "stone_bricks")
    cv = Canvas(p)

    def cell_x(c_): return x0 + 1 + P * c_
    def cell_z(r_): return z0 + 1 + P * r_
    for c_ in range(COLS):
        for r_ in range(ROWS):
            cv.box(cell_x(c_), GY + 1, cell_z(r_), cell_x(c_) + 2, GY + H, cell_z(r_) + 2, "air")
    for e in open_e:
        (c1, r1), (c2, r2) = sorted(tuple(e))
        if r1 == r2:
            cv.box(cell_x(c1) + 3, GY + 1, cell_z(r1), cell_x(c1) + 3, GY + H, cell_z(r1) + 2, "air")
        else:
            cv.box(cell_x(c1), GY + 1, cell_z(r1) + 3, cell_x(c1) + 2, GY + H, cell_z(r1) + 3, "air")
    # gate in the west border at the start row
    sr = cell_z(start[1])
    cv.box(x0, GY + 1, sr, x0, GY + 3, sr + 2, "air")
    cv.commit()
    for (a, b) in secrets:
        (c1, r1), (c2, r2) = sorted((a, b))
        if r1 == r2:
            p.fill(cell_x(c1) + 3, GY + 1, cell_z(r1), cell_x(c1) + 3, GY + H, cell_z(r1) + 2, leaves("azalea_flowered"))
        else:
            p.fill(cell_x(c1), GY + 1, cell_z(r1) + 3, cell_x(c1) + 2, GY + H, cell_z(r1) + 3, leaves("azalea_flowered"))
    # lights hidden in hedge posts
    for i in range(0, COLS + 1, 3):
        for j in range(0, ROWS + 1, 3):
            if 0 < i < COLS and 0 < j < ROWS:
                p.setblock(x0 + P * i, GY + 3, z0 + P * j, st("light_block", block_light_level=13))
    # --- centre room: fountain, beacon, chests ---
    rcx, rcz = cell_x(mid_c) + 1, cell_z(mid_r) + 1
    c = Canvas(p)
    c.box(rcx - 5, GY, rcz - 5, rcx + 5, GY, rcz + 5, "stone_bricks")
    c.box(rcx - 1, GY + 1, rcz - 1, rcx + 1, GY + 1, rcz + 1, "iron_block")
    c.set(rcx, GY + 2, rcz, "beacon")
    for k in range(4):
        c.box(rcx - 3 + (k % 2) * 6, GY + 1, rcz - 3 + (k // 2) * 6, rcx - 3 + (k % 2) * 6, GY + 3, rcz - 3 + (k // 2) * 6, "gold_block")
        c.set(rcx - 3 + (k % 2) * 6, GY + 4, rcz - 3 + (k // 2) * 6, "sea_lantern")
    c.commit()
    chest_pos = [(rcx - 4, rcz), (rcx + 4, rcz), (rcx, rcz - 4), (rcx, rcz + 4)]
    for (px_, pz_) in chest_pos:
        p.setblock(px_, GY + 1, pz_, "chest")
    loot = [[("diamond", 16), ("emerald", 32), ("gold_ingot", 64)], [("golden_apple", 16), ("cake", 4), ("cookie", 64)],
            [("elytra", 1), ("firework_rocket", 64), ("wind_charge", 16)], [("totem_of_undying", 1), ("trident", 1), ("netherite_ingot", 2)]]
    for (px_, pz_), items in zip(chest_pos, loot):
        for s, (it, ct) in enumerate(items):
            p.item(px_, GY + 1, pz_, s, it, ct)
    # --- secret hatch (dead end far from the gate) -> tunnel -> ladder up inside the centre room ---
    dead = [u for u in adj if len(adj[u]) == 1 and u not in room and u != start]
    hatch = max(dead, key=lambda u: d_start[u])
    hx, hz = cell_x(hatch[0]) + 1, cell_z(hatch[1]) + 1
    ty = GY - 4
    p.fill(hx, ty + 1, hz, hx, GY - 1, hz, "air")
    p.fill(hx, GY, hz, hx, GY, hz, trapdoor("spruce", 0, False, True))
    p.fill(hx, ty + 1, hz, hx, GY - 1, hz, ladder("W"))
    p.fill(min(hx, rcx), ty + 1, hz, max(hx, rcx), ty + 2, hz, "air")
    p.fill(rcx, ty + 1, min(hz, rcz), rcx, ty + 2, max(hz, rcz), "air")
    # exit ladder inside the centre room (corner), hole through the floor
    ex, ez = rcx + 3, rcz + 3
    p.fill(ex, ty + 1, ez, ex, GY, ez, "air")
    p.fill(ex, ty + 1, ez, ex, GY - 1, ez, ladder("W"))
    p.fill(min(rcx, ex), ty + 1, rcz, max(rcx, ex), ty + 2, rcz, "air")
    p.fill(ex, ty + 1, min(rcz, ez), ex, ty + 2, max(rcz, ez), "air")
    # signs: arch over the gate + "MAZE" on the border, start / goal markers
    c = Canvas(p)
    c.box(x0 - 1, GY + 1, sr - 1, x0 - 1, GY + 9, sr - 1, "quartz_pillar"); c.box(x0 - 1, GY + 1, sr + 3, x0 - 1, GY + 9, sr + 3, "quartz_pillar")
    c.box(x0 - 1, GY + 10, sr - 1, x0 - 1, GY + 10, sr + 3, "quartz_block")
    c.commit()
    c = Canvas(p)
    text(c, "MAZE", x0 + 30, GY + 8, z0, "light_blue_concrete", face="N", scale=1)
    c.commit()
    p.maze_info = dict(hatch=(hx, hz), centre=(rcx, rcz), gate=(x0, sr), secrets=len(secrets))
    p.summon(rcx, GY + 1, rcz, "iron_golem")


# ========================================================================================
# stadium
# ========================================================================================
def z_stadium(p, rng):
    p.zone = "stadium"
    cx, cz = STADIUM_C
    hx0, hz0 = 14, 22                      # half size of the pitch
    TRACK, TIERS = 5, 9
    OUTER = TRACK + 2 * TIERS + 3          # distance from the pitch edge to the outer wall
    c = Canvas(p)
    sections = ["red", "blue", "yellow", "lime"]
    for x in range(cx - hx0 - OUTER, cx + hx0 + OUTER + 1):
        for z in range(cz - hz0 - OUTER, cz + hz0 + OUTER + 1):
            dx = max(abs(x - cx) - hx0, 0)
            dz = max(abs(z - cz) - hz0, 0)
            d = math.hypot(dx, dz)
            if dx == 0 and dz == 0:
                continue                                           # the pitch itself (painted below)
            if d <= TRACK:
                c.set(x, GY, z, "red_concrete")
                continue
            t = int((d - TRACK - 1) // 2)
            if 0 <= t < TIERS:
                ang = (math.degrees(math.atan2(z - cz, x - cx)) + 360) % 360
                col = sections[int(ang // 90) % 4] if t % 2 == 0 else "white"
                if t > 0:
                    c.box(x, GY + 1, z, x, GY + t, z, "stone_bricks")
                c.set(x, GY + t + 1, z, concrete(col))
            elif t >= TIERS and d <= OUTER:
                c.box(x, GY + 1, z, x, GY + TIERS + 4, z, "light_gray_concrete")
    # pitch + markings
    w = "white_concrete"
    c.box(cx - hx0, GY, cz - hz0, cx + hx0, GY, cz + hz0, "green_concrete")
    for i in range(0, 2 * hz0 + 1, 6):
        c.box(cx - hx0, GY, cz - hz0 + i, cx + hx0, GY, min(cz - hz0 + i + 2, cz + hz0), "lime_concrete")
    c.box(cx - hx0, GY, cz - hz0, cx + hx0, GY, cz - hz0, w); c.box(cx - hx0, GY, cz + hz0, cx + hx0, GY, cz + hz0, w)
    c.box(cx - hx0, GY, cz - hz0, cx - hx0, GY, cz + hz0, w); c.box(cx + hx0, GY, cz - hz0, cx + hx0, GY, cz + hz0, w)
    c.box(cx - hx0, GY, cz, cx + hx0, GY, cz, w)
    c.disc(cx, cz, GY, 6, w, r_in=5)
    for s_ in (-1, 1):                                             # penalty areas + goals
        zz = cz + s_ * hz0
        c.box(cx - 6, GY, zz - s_ * 8, cx + 6, GY, zz - s_ * 8, w)
        c.box(cx - 6, GY, min(zz, zz - s_ * 8), cx - 6, GY, max(zz, zz - s_ * 8), w)
        c.box(cx + 6, GY, min(zz, zz - s_ * 8), cx + 6, GY, max(zz, zz - s_ * 8), w)
        c.box(cx - 4, GY + 1, zz, cx - 4, GY + 3, zz, "iron_bars"); c.box(cx + 4, GY + 1, zz, cx + 4, GY + 3, zz, "iron_bars")
        c.box(cx - 4, GY + 4, zz, cx + 4, GY + 4, zz, "iron_bars")
        c.box(cx - 3, GY + 1, zz + s_, cx + 3, GY + 3, zz + s_, "white_stained_glass_pane")
    c.commit()
    # tunnels (vomitories) through the stands at the four axis points
    ex, ez = hx0 + OUTER, hz0 + OUTER
    p.fill(cx - 2, GY + 1, cz - ez, cx + 2, GY + 4, cz - hz0 - TRACK - 1, "air")
    p.fill(cx - 2, GY + 1, cz + hz0 + TRACK + 1, cx + 2, GY + 4, cz + ez, "air")
    p.fill(cx - ex, GY + 1, cz - 2, cx - hx0 - TRACK - 1, GY + 4, cz + 2, "air")
    p.fill(cx + hx0 + TRACK + 1, GY + 1, cz - 2, cx + ex, GY + 4, cz + 2, "air")
    # floodlight towers
    for sx, sz in ((cx - ex + 4, cz - ez + 4), (cx + ex - 5, cz - ez + 4), (cx - ex + 4, cz + ez - 5), (cx + ex - 5, cz + ez - 5)):
        p.fill(sx, GY + 1, sz, sx + 1, GY + 34, sz + 1, "iron_block")
        p.fill(sx - 2, GY + 35, sz - 2, sx + 3, GY + 36, sz + 3, "sea_lantern")
    c = Canvas(p)
    tw = text_width("STADIUM", 2)
    text(c, "STADIUM", cx + tw // 2, GY + 5, cz - ez, "yellow_concrete", face="N", scale=2)
    c.commit()
    p.summon(cx, GY + 1, cz, "horse")


# ========================================================================================
# water park
# ========================================================================================
def slide_cells(start, d0, toks):
    cells = [start]
    x, y, z = start
    d = d0
    for tok in toks:
        if tok[0] == "S":                                   # shallow slope: drop 1 every 2 cells
            for k in range(tok[1]):
                dx, dz = DIRS[d]; x, z = x + dx, z + dz
                if k % 2 == 1:
                    y -= 1
                cells.append((x, y, z))
        elif tok[0] == "F":
            for _ in range(tok[1]):
                dx, dz = DIRS[d]; x, z = x + dx, z + dz; cells.append((x, y, z))
        elif tok[0] == "R":
            d = RIGHT_OF[d]
        elif tok[0] == "L":
            d = LEFT_OF[d]
    return cells, d


def z_waterpark(p, rng):
    p.zone = "waterpark"
    x0, z0, x1, z1 = WATERPARK
    p.fill(x0, GY, z0, x1, GY, z1, "smooth_sandstone")
    # ---- wave pool with a sloping beach ----
    px0, pz0, px1, pz1 = 470, 360, 506, 392
    c = Canvas(p)
    for x in range(px0, px1 + 1):
        depth = 4 if x < px0 + 18 else max(0, 4 - (x - (px0 + 18)) // 3)
        if depth > 0:
            c.box(x, GY - depth, pz0, x, GY - depth, pz1, "light_blue_concrete")
            c.box(x, GY - depth + 1, pz0, x, GY, pz1, "water")
    c.box(px0 - 1, GY, pz0 - 1, px1 + 1, GY, pz0 - 1, "quartz_block"); c.box(px0 - 1, GY, pz1 + 1, px1 + 1, GY, pz1 + 1, "quartz_block")
    c.box(px0 - 1, GY, pz0 - 1, px0 - 1, GY, pz1 + 1, "quartz_block")
    c.commit()
    # ---- lazy river: rectangular ring around a palm island ----
    lx0, lz0, lx1, lz1 = 512, 358, 552, 388
    p.fill(lx0, GY - 2, lz0, lx1, GY - 2, lz1, "light_blue_concrete")
    p.fill(lx0, GY - 1, lz0, lx1, GY, lz1, "water")
    p.fill(lx0 + 5, GY - 2, lz0 + 5, lx1 - 5, GY - 1, lz1 - 5, "dirt")
    p.fill(lx0 + 5, GY, lz0 + 5, lx1 - 5, GY, lz1 - 5, "grass_block")
    for (a_, b_, c_, d_) in ((lx0 - 1, lz0 - 1, lx1 + 1, lz0 - 1), (lx0 - 1, lz1 + 1, lx1 + 1, lz1 + 1),
                             (lx0 - 1, lz0 - 1, lx0 - 1, lz1 + 1), (lx1 + 1, lz0 - 1, lx1 + 1, lz1 + 1)):
        p.fill(a_, GY, b_, c_, GY, d_, "quartz_block")
    for tx, tz in ((520, 366), (530, 372), (540, 366), (524, 378), (538, 376), (544, 372)):
        p.decor("palm", tx, GY + 1, tz)
    # ---- toddler splash pad with mushroom fountains ----
    sx0, sz0 = 470, 402
    c = Canvas(p)
    c.box(sx0, GY - 1, sz0, sx0 + 22, GY - 1, sz0 + 18, "light_blue_concrete")
    c.box(sx0, GY, sz0, sx0 + 22, GY, sz0 + 18, "water")
    c.commit()
    for (fx, fz, h) in ((sx0 + 4, sz0 + 4, 4), (sx0 + 11, sz0 + 9, 6), (sx0 + 18, sz0 + 14, 4), (sx0 + 5, sz0 + 14, 5), (sx0 + 17, sz0 + 4, 5)):
        p.fill(fx, GY, fz, fx, GY + h - 1, fz, "quartz_pillar")
        p.setblock(fx, GY + h, fz, "water")
    # ---- three tower slides (28 cells long, drop 14) ending in plunge pools ----
    slides = [(518, 440, "red", [("S", 16), ("L",), ("S", 6), ("R",), ("S", 6)]),
              (534, 440, "yellow", [("S", 28)]),
              (544, 440, "lime", [("S", 20), ("R",), ("S", 4), ("L",), ("S", 4)])]
    TOP = GY + 14
    for tx, tz, col, toks in slides:
        c = Canvas(p)
        c.box(tx - 2, GY + 1, tz - 2, tx + 2, TOP, tz + 2, "quartz_bricks")
        c.box(tx - 1, GY + 1, tz - 1, tx + 1, TOP, tz + 1, "air")
        c.box(tx - 3, TOP, tz - 3, tx + 3, TOP, tz + 3, concrete(col))
        c.box(tx - 3, TOP + 1, tz - 3, tx + 3, TOP + 1, tz + 3, "iron_bars")
        c.box(tx - 1, TOP + 1, tz - 3, tx + 1, TOP + 1, tz - 3, "air")                      # slide mouth
        c.box(tx, GY + 1, tz + 1, tx, TOP, tz + 1, ladder("N"))
        c.box(tx - 1, GY + 1, tz + 2, tx + 1, GY + 3, tz + 2, "air")                         # ground door
        for yy in range(GY + 4, TOP, 5):
            c.set(tx, yy, tz, st("light_block", block_light_level=12))
        c.commit()
        cells, _ = slide_cells((tx, TOP, tz - 3), "N", toks)
        cellset = {(a_, b_) for a_, _, b_ in cells}
        c = Canvas(p)
        for i, (x, y, z) in enumerate(cells):
            c.set(x, y - 1, z, "light_blue_concrete")
            c.set(x, y, z, "water")
            for ddx, ddz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + ddx, z + ddz) not in cellset:
                    c.set(x + ddx, y - 1, z + ddz, concrete(col))
                    c.box(x + ddx, y, z + ddz, x + ddx, y + 1, z + ddz, glass(col))
            if i % 6 == 0 and y - 2 > GY:
                c.box(x, GY + 1, z, x, y - 2, z, "quartz_pillar")
        c.commit()
        ex, ey, ez = cells[-1]
        pc = Canvas(p)
        pc.box(ex - 4, GY - 3, ez - 9, ex + 4, GY - 3, ez - 1, "light_blue_concrete")
        pc.box(ex - 4, GY - 2, ez - 9, ex + 4, GY, ez - 1, "water")
        pc.box(ex - 5, GY, ez - 10, ex + 5, GY, ez - 10, "quartz_block")
        pc.box(ex - 5, GY, ez - 10, ex - 5, GY, ez - 1, "quartz_block"); pc.box(ex + 5, GY, ez - 10, ex + 5, GY, ez - 1, "quartz_block")
        pc.commit()
        xs_ = [a_ for a_, _, _ in cells]; zs_ = [b_ for _, _, b_ in cells]
        p.keep_out(min(xs_) - 6, min(zs_) - 11, max(xs_) + 6, tz + 4, "water slide")
    # ---- cabanas, lifeguard chairs, palms (kept clear of every pool and slide) ----
    p.keep_out(468, 358, 508, 394, "wave pool"); p.keep_out(510, 356, 554, 390, "lazy river")
    p.keep_out(469, 401, 493, 421, "splash pad")
    for (sx_, sz_) in ((496, 404), (496, 416), (496, 428), (476, 428), (486, 428)):
        p.decor("stall", sx_, GY + 1, sz_)
    c = Canvas(p)
    for lx_, lz_ in ((508, 394), (557 - 4, 400)):
        c.box(lx_, GY + 1, lz_, lx_, GY + 5, lz_, "oak_fence")
        c.box(lx_ - 1, GY + 6, lz_ - 1, lx_ + 1, GY + 6, lz_ + 1, "red_wool")
        c.set(lx_, GY + 5, lz_ + 1, stairs("oak", "N"))
    c.commit()
    for (tx, tz) in ((466, 356), (466, 436), (500, 436), (486, 436), (508, 430)):
        p.decor("palm", tx, GY + 1, tz)
    # ---- perimeter fence, entrance gate and sign (west side, facing the stadium road) ----
    for (a_, b_, c_, d_) in ((x0, z0, x1, z0), (x0, z1, x1, z1), (x1, z0, x1, z1)):
        p.fill(a_, GY + 1, b_, c_, GY + 2, d_, "iron_bars")
    p.fill(x0, GY + 1, z0, x0, GY + 2, 392, "iron_bars"); p.fill(x0, GY + 1, 408, x0, GY + 2, z1, "iron_bars")
    c = Canvas(p)
    c.box(x0, GY + 1, 391, x0, GY + 12, 391, "quartz_pillar"); c.box(x0, GY + 1, 409, x0, GY + 12, 409, "quartz_pillar")
    c.box(x0, GY + 8, 391, x0, GY + 14, 409, "light_blue_concrete")
    text(c, "WATER", x0 - 1, GY + 9, 400 + text_width("WATER", 1) // 2, "white_concrete", face="W", scale=1)
    c.commit()


# ========================================================================================
# orchestration
# ========================================================================================
def _zone_registry():
    return [
        ("terraform", lambda p, r: z_terraform(p)),
        ("river", lambda p, r: z_river(p)),
        ("roads", z_roads),
        ("bridge", lambda p, r: z_bridge(p)),
        ("street", z_street_furniture),
        ("metro", z_metro),
        ("villages", z_villages),
        ("airstrip", z_airstrip),
        ("sky", z_sky),
        ("atlantis", z_atlantis),
        ("subway", z_subway),
        ("themepark", z_theme_park),
        ("maze", z_maze),
        ("stadium", z_stadium),
        ("waterpark", z_waterpark),
    ]


def build_plan(ox, oz, seed, only=None):
    p = Plan(ox, oz)
    z_templates(p)                       # always first: later zones load these structures
    for ent in ENTRANCES:                # metro staircases are carved last, so nothing may be planted on them
        p.keep_out(*entrance_rect(*ent), "metro entrance")
    for name, fn in _zone_registry():
        if only and name not in only:
            continue
        fn(p, random.Random(f"{seed}-{name}"))
    return p


# ========================================================================================
# self-check
# ========================================================================================
_ALLOWED = ("fill ", "setblock ", "summon ", "structure ", "replaceitem ", "tickingarea ", "gamerule ", "say ", "execute ")


def self_check(plan):
    problems = []
    total = 0
    for tile, cmds in plan.tiles.items():
        for cmd in cmds:
            total += 1
            if not cmd.startswith(_ALLOWED):
                problems.append(f"unknown verb: {cmd[:60]}")
                continue
            parts = cmd.split()
            if parts[0] == "fill":
                x1, y1, z1, x2, y2, z2 = map(int, parts[1:7])
                vol = (abs(x2 - x1) + 1) * (abs(y2 - y1) + 1) * (abs(z2 - z1) + 1)
                if vol > MAX_FILL:
                    problems.append(f"fill too big ({vol}): {cmd[:80]}")
                if not (MIN_Y <= min(y1, y2) and max(y1, y2) <= MAX_Y):
                    problems.append(f"fill y out of range: {cmd[:80]}")
            elif parts[0] == "setblock":
                y = int(parts[2])
                if not (MIN_Y <= y <= MAX_Y):
                    problems.append(f"setblock y out of range: {cmd[:80]}")
            if len(cmd) > 400:
                problems.append(f"command too long ({len(cmd)}): {cmd[:60]}")
    return total, problems


# ========================================================================================
# staging writer
# ========================================================================================
WRAP = "execute in overworld run "


def tile_bounds(plan, tx, tz):
    return (plan.ox + tx * TILE, plan.oz + tz * TILE, plan.ox + tx * TILE + TILE - 1, plan.oz + tz * TILE + TILE - 1)


def write_staging(plan, out_dir, batch_size=64, load_wait=20.0, wrap=True, touch_gamerules=True, spawn=None):
    out = Path(out_dir)
    if out.exists():
        for f in out.glob("*.json"):
            f.unlink()
        for f in out.glob("WORLD_GUIDE.txt"):
            f.unlink()
    out.mkdir(parents=True, exist_ok=True)
    pre = (WRAP if wrap else "")
    manifest = []
    idx = 0

    def emit(kind, tile, cmds, wait_after=0.0, label=""):
        nonlocal idx
        idx += 1
        tag = f"t{tile[0]}{tile[1]}" if tile else "all"
        name = f"{idx:04d}_{kind}_{tag}{label}.json"
        (out / name).write_text(json.dumps(cmds))
        manifest.append(dict(file=name, kind=kind, tile=list(tile) if tile else None, commands=len(cmds), wait_after=wait_after))

    tile_names = {t: f"{PREFIX}_t{t[0]}_{t[1]}" for t in sorted(plan.tiles)}
    prelude = []
    if touch_gamerules:
        prelude += ["gamerule sendcommandfeedback false", "gamerule commandblockoutput false"]
    prelude += [pre + f"tickingarea remove {n}" for n in tile_names.values()]            # clean up any aborted earlier run
    emit("prelude", None, prelude, wait_after=2.0)

    for tile in sorted(plan.tiles, key=lambda t: (t[1], t[0])):
        x1, z1, x2, z2 = tile_bounds(plan, *tile)
        name = tile_names[tile]
        emit("load", tile, [pre + f"tickingarea add {x1 - MARGIN} 0 {z1 - MARGIN} {x2 + MARGIN} 0 {z2 + MARGIN} {name}"], wait_after=load_wait)
        cmds = plan.tiles[tile]
        for i in range(0, len(cmds), batch_size):
            chunk = [pre + c for c in cmds[i:i + batch_size]]
            emit("build", tile, chunk, label=f"_{i // batch_size:03d}")
        emit("unload", tile, [pre + f"tickingarea remove {name}"], wait_after=1.0)

    fin = [pre + f"structure delete {PREFIX}_{n}" for n in sorted(plan.tpl)]
    if touch_gamerules:
        fin += ["gamerule sendcommandfeedback true", "gamerule commandblockoutput true"]
    if spawn is not None:
        fin += [pre + f"setworldspawn {spawn[0]} {spawn[1]} {spawn[2]}"]
    fin += ["say AtlantisMetro playground build finished!"]
    emit("finale", None, fin, wait_after=1.0)
    (out / "manifest.json").write_text(json.dumps(dict(files=manifest, origin=[plan.ox, plan.oz]), indent=1))
    return manifest


# ========================================================================================
# world guide
# ========================================================================================
def guide_text(plan):
    ox, oz = plan.ox, plan.oz

    def pos(lx, y, lz):
        return f"{ox + lx} {y} {oz + lz}"
    zones = [
        ("Metro Central plaza (spawn-friendly)", 308, GY + 2, 252, "rainbow plaza, fountain, clock tower, METRO subway entrances"),
        ("Skyscraper downtown", 224, GY + 2, 224, "glass towers with rooftop helipads (ladders inside)"),
        ("Suspension bridge", 75, GY + 2, 224, "highway over the river"),
        ("West village + farms", 30, GY + 2, 200, "houses, well, market, farm plots, animal pens"),
        ("Hamlet + windmill", 30, GY + 2, 60, "small countryside hamlet west of the river"),
        ("Ground airfield", 220, GY + 2, 30, "runway, hangar with elytra lockers, control tower, FLY launch tower"),
        ("Sky City (floating, y=180)", 448, SKY_Y + 2, 40, "castle island + airfield plate; reach it with the SKY LIFT, elytra, or by flying"),
        ("Sky Lift (ground)", 404, GY + 2, 70, "open the door, step into the water column: it carries you up to the Sky City"),
        ("Sky Port runway (y=180)", 448, SKY_Y + 2, 84, "runway with lights, planes, hay landing zone"),
        ("Atlantis entrance", plan.atlantis_info["door"][0] if hasattr(plan, "atlantis_info") else 335, GY + 2, plan.atlantis_info["door"][1] + 2 if hasattr(plan, "atlantis_info") else 348, "walk down the stairs, through the lit tunnel under the lake, into the dome"),
        ("Atlantis dome (underwater)", 280, 27, 392, "geodesic glass+prismarine dome, palace with treasure chests"),
        ("Subway hub (Metro Central)", 280, SUB_Y + 3, 224, "3 shuttle lines: Village, Fun Park, Atlantis. Sit in the waiting cart, press the stone button beside it; at the far end the cart waits for the ride back"),
        ("Theme park gate", 470, GY + 2, 224, "ferris wheel, carousel, drop tower, bumper cars, Rainbow Racer coaster"),
        ("Roller coaster station", plan.coaster_info["station"][0] if hasattr(plan, "coaster_info") else 500, GY + 3,
         plan.coaster_info["station"][2] + 4 if hasattr(plan, "coaster_info") else 326, "carts circle the track on their own and slow to a crawl here: hop in! (the stone button gives a boost)"),
        ("Hedge maze gate", MAZE[0] - 3, GY + 2, plan.maze_info["gate"][1] + 1 if hasattr(plan, "maze_info") else 400, "find the centre: beacon + treasure chests. Flowering hedge = secret shortcut"),
        ("Stadium", STADIUM_C[0], GY + 2, STADIUM_C[1], "pitch, track, 9 tiers of colourful seats, floodlights"),
        ("Water park", 500, GY + 2, 380, "wave pool, lazy river, splash pad, 3 slides"),
    ]
    lines = ["ATLANTISMETRO WORLD GUIDE", "=" * 60,
             f"map origin (north-west corner): x={ox} z={oz}   size {MAP_W} x {MAP_D}   ground y={GY + 1}", "",
             "Teleport (needs operator permission):", ""]
    for name, lx, y, lz, note in zones:
        lines.append(f"  /tp @s {pos(lx, y, lz)}    # {name}: {note}")
    lines += ["", "Zone command counts:"]
    for z, n in plan.zone_count.most_common():
        lines.append(f"  {z:18s} {n:6d}")
    lines += ["", "Entities summoned:"] + [f"  {k:14s} {v}" for k, v in sorted(plan.entities.items())]
    return "\n".join(lines) + "\n"


# ========================================================================================
# feeder: drip staged batches into the bridge queue, one at a time
# ========================================================================================
def bridge_connected(port):
    """True if some TCP connection is ESTABLISHED on a local port (the Minecraft client talking to bridge.js)"""
    want = f"{port:04X}"
    for fn in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(fn) as fh:
                next(fh)
                for line in fh:
                    cols = line.split()
                    if cols[1].rsplit(":", 1)[-1] == want and cols[3] == "01":
                        return True
        except OSError:
            continue
    return False


def feed(staging, queue, rate, delay, timeout, resume, port, force):
    staging, queue = Path(staging), Path(queue)
    mf = json.loads((staging / "manifest.json").read_text())["files"]
    prog_file = staging / "progress.json"
    start = 0
    if resume and prog_file.exists():
        start = json.loads(prog_file.read_text()).get("next", 0)
    elif prog_file.exists():
        prog_file.unlink()
    queue.mkdir(parents=True, exist_ok=True)
    stale = list(queue.glob("*.json"))
    if stale and not force:
        sys.exit(f"queue {queue} already contains {len(stale)} .json file(s). Let the bridge drain them, or pass --force.")
    if not bridge_connected(port) and not force:
        sys.exit(f"nothing is connected to the bridge on port {port}.\n"
                 f"  1. start the bridge:   cd ~/mc-bedrock/ai-builder && node bridge.js\n"
                 f"  2. in Minecraft (as an operator):   /connect ws://localhost:{port}\n"
                 f"  3. stand somewhere safe, then re-run with --feed   (or --force to skip this check)")
    total = sum(f["commands"] for f in mf[start:])
    t0 = time.time()
    done = 0
    print(f"feeding {len(mf) - start} files / {total} commands into {queue}")
    for i in range(start, len(mf)):
        f = mf[i]
        src = staging / f["file"]
        tmp = queue / (f["file"] + ".tmp")           # bridge ignores non-.json names
        dst = queue / f["file"]
        tmp.write_text(src.read_text())
        os.replace(tmp, dst)                         # atomic: bridge never sees a half-written file
        waited = 0.0
        while dst.exists():
            time.sleep(0.25); waited += 0.25
            if waited > timeout:
                prog_file.write_text(json.dumps({"next": i}))
                sys.exit(f"\nbridge did not consume {f['file']} within {timeout}s (is Minecraft still connected?). "
                         f"Progress saved; fix it and re-run with --feed --resume.")
        done += f["commands"]
        prog_file.write_text(json.dumps({"next": i + 1}))
        pause = max(delay, f["commands"] / rate) + f["wait_after"]      # never hand the game more than `rate` cmds/s
        speed = done / max(time.time() - t0, 1e-6)                    # measured, for the ETA only (do not reuse `rate`)
        eta = (total - done) / max(speed, 1e-6) if done else 0
        print(f"\r[{i + 1:4d}/{len(mf)}] {f['kind']:7s} {f['file'][:34]:34s} {done:6d}/{total} cmds  ETA ~{eta / 60:4.1f} min ", end="", flush=True)
        time.sleep(pause)
    print("\ndone. All batches delivered.")


# ========================================================================================
# CLI
# ========================================================================================
def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Generate the AtlantisMetro playground as throttled Bedrock command batches.")
    ap.add_argument("--origin", nargs=2, type=int, metavar=("X", "Z"), default=[-288, -224],
                    help="world x,z of the map's north-west corner, multiples of 16 (default centres the map on 0,0)")
    ap.add_argument("--seed", default="atlantis", help="random seed (same seed = same world)")
    ap.add_argument("--out", default=str(here / "staging"), help="staging folder for the generated batches")
    ap.add_argument("--queue", default=str(here / "queue"), help="bridge queue folder (used by --feed)")
    ap.add_argument("--batch-size", type=int, default=64, help="max commands per JSON file (default 64)")
    ap.add_argument("--load-wait", type=float, default=20.0, help="seconds to wait after each tickingarea add so chunks can load (default 20)")
    ap.add_argument("--rate", type=float, default=15.0,
                    help="max commands per second handed to the game when feeding (default 15; the game executes ~20/s)")
    ap.add_argument("--delay", type=float, default=0.5, help="minimum seconds between files when feeding (default 0.5)")
    ap.add_argument("--timeout", type=float, default=90.0, help="seconds to wait for the bridge to consume a file")
    ap.add_argument("--port", type=int, default=8080, help="bridge websocket port (connection check)")
    ap.add_argument("--only", default="", help="comma list of zones: " + ",".join(n for n, _ in _zone_registry()))
    ap.add_argument("--feed", action="store_true", help="drip the staged batches into the bridge queue")
    ap.add_argument("--resume", action="store_true", help="with --feed: continue where the last feed stopped")
    ap.add_argument("--force", action="store_true", help="with --feed: skip the connection / empty-queue checks")
    ap.add_argument("--no-wrap", action="store_true", help="do not prefix commands with 'execute in overworld run'")
    ap.add_argument("--no-gamerules", action="store_true", help="do not toggle sendcommandfeedback/commandblockoutput")
    ap.add_argument("--set-spawn", action="store_true", help="finish with /setworldspawn at the Metro Central plaza")
    ap.add_argument("--guide", action="store_true", help="print the teleport guide and exit")
    a = ap.parse_args()

    if a.feed and a.resume and (Path(a.out) / "manifest.json").exists():
        feed(a.out, a.queue, a.rate, a.delay, a.timeout, True, a.port, a.force)
        return
    only = set(s for s in a.only.split(",") if s)
    ox, oz = a.origin
    t0 = time.time()
    plan = build_plan(ox, oz, a.seed, only or None)
    total, problems = self_check(plan)
    if problems:
        print(f"SELF-CHECK FAILED ({len(problems)} problems), first 15:")
        for pr in problems[:15]:
            print("  ", pr)
        sys.exit(2)
    guide = guide_text(plan)
    if a.guide:
        print(guide)
        return
    spawn = (ox + 308, GY + 2, oz + 252) if a.set_spawn else None
    manifest = write_staging(plan, a.out, a.batch_size, a.load_wait, not a.no_wrap, not a.no_gamerules, spawn)
    (Path(a.out) / "WORLD_GUIDE.txt").write_text(guide)
    builds = sum(1 for m in manifest if m["kind"] == "build")
    est = (sum(max(a.delay, m["commands"] / a.rate) + m["wait_after"] + 0.8 for m in manifest)) / 60   # 0.8 s = bridge read delay + polling
    print(f"generated {total:,} commands in {len(manifest)} files ({builds} build batches, {len(plan.tiles)} tiles) "
          f"in {time.time() - t0:.1f}s -> {a.out}")
    print(f"self-check passed: every /fill <= {MAX_FILL} blocks, all coordinates inside the map, only known verbs")
    print("per-zone commands:", ", ".join(f"{z}={n}" for z, n in plan.zone_count.most_common()))
    if plan.skipped:
        print("decor skipped because something was in the way:", dict(plan.skipped))
    print(f"estimated feed time at --rate {a.rate:g} cmds/s: ~{est:.0f} min")
    if a.feed:
        feed(a.out, a.queue, a.rate, a.delay, a.timeout, False, a.port, a.force)
    else:
        print(f"next: start the bridge, /connect from Minecraft, then:  python3 {Path(__file__).name} --feed")


if __name__ == "__main__":
    main()
