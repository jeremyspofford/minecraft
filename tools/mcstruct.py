#!/usr/bin/env python3
"""Minimal Bedrock .mcstructure writer (little-endian NBT).
    from mcstruct import Struct
    s = Struct(sx, sy, sz); s.set(x,y,z,'quartz_stairs ["weirdo_direction"=3,"upside_down_bit"=false]'); s.fill(x1,y1,z1,x2,y2,z2,'stone')
    s.save('/path/name.mcstructure')
Blocks are given in the same text form used by /setblock:  name [states].  Unset cells are air.
Load in game:  /structure load <namespace>:<name> x y z [0_degrees|90_degrees|180_degrees|270_degrees] [none|x|z|xz]"""
import re, struct

BLOCK_VERSION = 18153475          # block-state version; the game upgrades older ones

def _s(b): return struct.pack("<H", len(b)) + b
def _name(n): return _s(n.encode())
def tag(t, name, payload): return bytes([t]) + _name(name) + payload
def p_int(v): return struct.pack("<i", v)
def p_byte(v): return struct.pack("<b", v)
def p_str(v): return _s(v.encode())
def p_list(t, items): return bytes([t]) + struct.pack("<i", len(items)) + b"".join(items)
def p_comp(entries): return b"".join(entries) + b"\x00"

# Java names that do not exist in Bedrock.  `structure load` accepts them WITHOUT an error and leaves "unknown" placeholder blocks in the world, so they are corrected here for every generator.
JAVA_NAMES = {"cobblestone_stairs": "stone_stairs", "bricks": "brick_block", "dirt_path": "grass_path", "terracotta": "hardened_clay", "dead_bush": "deadbush", "jack_o_lantern": "lit_pumpkin",
              "cobweb": "web", "oak_fence_gate": "fence_gate"}

def parse_block(text):
    """'quartz_stairs ["a"=3,"b"=false,"c"="x"]'  ->  ('minecraft:quartz_stairs', {a:3,b:False,c:'x'})"""
    text = text.strip()
    m = re.match(r"^([a-z0-9_:]+)\s*(\[(.*)\])?$", text)
    if not m: raise ValueError("bad block: " + text)
    name = m.group(1)
    if ":" not in name: name = "minecraft:" + name
    states = {}
    if m.group(3):
        for part in re.findall(r'"([^"]+)"\s*=\s*("[^"]*"|true|false|-?\d+)', m.group(3)):
            k, v = part
            states[k] = (v == "true") if v in ("true", "false") else (v.strip('"') if v.startswith('"') else int(v))
    return name, states

def state_tag(k, v):
    if isinstance(v, bool): return tag(1, k, p_byte(1 if v else 0))
    if isinstance(v, int): return tag(3, k, p_int(v))
    return tag(8, k, p_str(v))

class Struct:
    def __init__(self, sx, sy, sz):
        self.sx, self.sy, self.sz = sx, sy, sz
        self.palette = [("minecraft:air", {})]
        self.pidx = {("minecraft:air", ()): 0}
        self.cells = [0] * (sx * sy * sz)
    def _id(self, block):
        if block == "void": return -1                   # -1 = 'no block here': existing blocks are left untouched on load
        name, states = parse_block(block) if isinstance(block, str) else block
        if name[10:] in JAVA_NAMES: name = "minecraft:" + JAVA_NAMES[name[10:]]
        key = (name, tuple(sorted(states.items())))
        if key not in self.pidx:
            self.pidx[key] = len(self.palette); self.palette.append((name, states))
        return self.pidx[key]
    def idx(self, x, y, z): return (x * self.sy + y) * self.sz + z
    def set(self, x, y, z, block):
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz: self.cells[self.idx(x, y, z)] = self._id(block)
    def fill(self, x1, y1, z1, x2, y2, z2, block):
        i = self._id(block)
        for x in range(max(0, min(x1, x2)), min(self.sx - 1, max(x1, x2)) + 1):
            for y in range(max(0, min(y1, y2)), min(self.sy - 1, max(y1, y2)) + 1):
                base = (x * self.sy + y) * self.sz
                for z in range(max(0, min(z1, z2)), min(self.sz - 1, max(z1, z2)) + 1):
                    self.cells[base + z] = i
    def get(self, x, y, z):
        i = self.cells[self.idx(x, y, z)]
        return "void" if i < 0 else self.palette[i][0]
    def fill_all(self, block):
        i = self._id(block); self.cells = [i] * len(self.cells)
    def to_bytes(self):
        pal = []
        for name, states in self.palette:
            pal.append(p_comp([tag(8, "name", p_str(name)), tag(10, "states", p_comp([state_tag(k, v) for k, v in sorted(states.items())])),
                               tag(3, "version", p_int(BLOCK_VERSION))]))
        primary = [p_int(v) for v in self.cells]
        secondary = [p_int(-1)] * len(self.cells)
        structure = p_comp([
            tag(9, "block_indices", p_list(9, [p_list(3, primary), p_list(3, secondary)])),
            tag(9, "entities", p_list(10, [])),
            tag(10, "palette", p_comp([tag(10, "default", p_comp([
                tag(9, "block_palette", p_list(10, pal)), tag(10, "block_position_data", p_comp([]))]))])),
        ])
        root = p_comp([
            tag(3, "format_version", p_int(1)),
            tag(9, "size", p_list(3, [p_int(self.sx), p_int(self.sy), p_int(self.sz)])),
            tag(10, "structure", structure),
            tag(9, "structure_world_origin", p_list(3, [p_int(0), p_int(0), p_int(0)])),
        ])
        return b"\x0a" + _name("") + root
    # ---- support validation: blocks the game would pop off on placement (hanging lanterns under air, plants on planks ...) are fixed or removed here
    _SOFT = re.compile(r"(^|:)(air|water|flowing_water|lava|flowing_lava|iron_bars|chain|torch|soul_torch|lantern|soul_lantern|rail|powered_rail|detector_rail|activator_rail|ladder|vine|"
                       r"[a-z_]*(_pane|_fence|_fence_gate|_door|_trapdoor|_carpet|_sign|_wall_sign|_hanging_sign|_button|_pressure_plate|_banner|_bed|_candle|_slab|_stairs|_leaves|_sapling|_flower|_tulip|"
                       r"_azalea|_bush|_roots)|short_grass|tall_grass|fern|dandelion|poppy|azure_bluet|cornflower|oxeye_daisy|allium|brown_mushroom|red_mushroom|wheat|carrots|potatoes|"
                       r"flower_pot|snow_layer|cobweb|redstone_wire|lever|tripwire)$")
    _SOIL = re.compile(r"(^|:)(grass_block|dirt|coarse_dirt|podzol|rooted_dirt|moss_block|mud|muddy_mangrove_roots|farmland|dirt_path)$")
    _NEEDS_SOIL = re.compile(r"(^|:)([a-z_]*azalea|short_grass|tall_grass|fern|dandelion|poppy|azure_bluet|cornflower|oxeye_daisy|allium|red_tulip|[a-z_]*_sapling|brown_mushroom|red_mushroom)$")
    def validate_supports(self):
        fixed = 0; removed = 0
        def name(x, y, z):
            if not (0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz): return "void"
            i = self.cells[self.idx(x, y, z)]
            return "void" if i < 0 else self.palette[i][0]
        def solid(n): return n != "void" and not self._SOFT.search(n)
        def full_bottom_face(x, y, z):                      # the block above a hanging lantern must offer a full lower face (solid blocks, bottom slabs, upside-down-free stairs are NOT counted)
            n = name(x, y, z)
            if solid(n): return True
            if n.endswith("_slab"):
                i = self.cells[self.idx(x, y, z)]; st = self.palette[i][1]
                return st.get("minecraft:vertical_half", "bottom") == "bottom"
            return n in ("minecraft:iron_bars", "minecraft:chain") or n.endswith("_fence")
        for x in range(self.sx):
            for y in range(self.sy):
                for z in range(self.sz):
                    i = self.cells[self.idx(x, y, z)]
                    if i < 0: continue
                    n, st = self.palette[i]
                    if n.endswith("lantern") and n != "minecraft:sea_lantern":
                        hang = bool(st.get("hanging", False))
                        if hang and not full_bottom_face(x, y + 1, z):
                            if solid(name(x, y - 1, z)) or name(x, y - 1, z).endswith(("_fence", "_slab", "_stairs")):
                                self.cells[self.idx(x, y, z)] = self._id((n, {**st, "hanging": False})); fixed += 1
                            else: self.cells[self.idx(x, y, z)] = 0; removed += 1
                        elif not hang and name(x, y - 1, z) in ("void", "minecraft:air", "minecraft:water"): self.cells[self.idx(x, y, z)] = 0; removed += 1
                    elif self._NEEDS_SOIL.search(n) and not self._SOIL.search(name(x, y - 1, z)): self.cells[self.idx(x, y, z)] = 0; removed += 1
        self.support_fixes = (fixed, removed)
        return fixed, removed
    def save(self, path):
        self.validate_supports()
        open(path, "wb").write(self.to_bytes())

if __name__ == "__main__":
    # self-test structure: a 5x4x5 hut with a stair, a lantern, glass and a door gap -> used to verify loading + rotation in game
    s = Struct(5, 4, 5)
    s.fill(0, 0, 0, 4, 0, 4, "oak_planks")
    s.fill(0, 1, 0, 4, 2, 4, "cobblestone"); s.fill(1, 1, 1, 3, 2, 3, "air")
    s.fill(2, 1, 4, 2, 2, 4, "air")                                    # door gap on the +z side
    s.set(0, 2, 2, "glass"); s.set(4, 2, 2, "glass")
    s.set(2, 1, 1, 'quartz_stairs ["weirdo_direction"=3,"upside_down_bit"=false]')      # ascends toward -z
    s.set(2, 3, 2, 'lantern ["hanging"=false]')
    import sys
    s.save(sys.argv[1] if len(sys.argv) > 1 else "test.mcstructure")
    print("palette:", [p[0] for p in s.palette])
