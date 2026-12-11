// Boom Layer (kid world only): the block right under the surface becomes TNT.
// The world is split in 100x100 zones; each zone gets one TNT kind, neighbouring zones always differ.
// Water/lava columns are skipped, and no TNT is placed next to lava. Each chunk is done once (remembered
// in world dynamic properties), so TNT you dig out or blow up is never put back.
import { world, system } from "@minecraft/server";

const KIND_IDS = ["minecraft:tnt", "boom:lightning_tnt", "boom:fire_tnt", "boom:mega_tnt",
  "boom:frost_tnt", "boom:chicken_tnt", "boom:jump_tnt", "boom:cluster_tnt"];
const ZONE = 100;
const RADIUS = 5;           // chunks around each player
const mod = (a, n) => ((a % n) + n) % n;
const kindAt = (x, z) => mod(Math.floor(x / ZONE) + 3 * Math.floor(z / ZONE), KIND_IDS.length);

const GROUND = /^minecraft:(grass_block|dirt|coarse_dirt|dirt_with_roots|rooted_dirt|podzol|mycelium|sand|red_sand|suspicious_sand|gravel|suspicious_gravel|clay|mud|muddy_mangrove_roots|moss_block|pale_moss_block|stone|granite|diorite|andesite|deepslate|tuff|calcite|dripstone_block|sandstone|red_sandstone|.*terracotta|.*hardened_clay|snow|powder_snow|grass_path|dirt_path|farmland|cobblestone|mossy_cobblestone|smooth_basalt|.*_ore|packed_mud)$/;
const LIQUID = /^minecraft:(flowing_)?(water|lava)$|bubble_column/;
const NEVER = /^minecraft:(air|bedrock|tnt|water|flowing_water|lava|flowing_lava|bubble_column)$|^boom:/;

// ---- processed-chunk memory: one string of 1024 '0'/'1' per 32x32-chunk region
const regions = new Map();
const dirty = new Set();
function regKey(cx, cz) { return `L:${Math.floor(cx / 32)},${Math.floor(cz / 32)}`; }
function regGet(key) {
  let s = regions.get(key);
  if (s === undefined) { s = world.getDynamicProperty(key) ?? "0".repeat(1024); regions.set(key, s); }
  return s;
}
function isDone(cx, cz) { return regGet(regKey(cx, cz))[mod(cz, 32) * 32 + mod(cx, 32)] === "1"; }
function markDone(cx, cz) {
  const k = regKey(cx, cz), s = regGet(k), i = mod(cz, 32) * 32 + mod(cx, 32);
  regions.set(k, s.slice(0, i) + "1" + s.slice(i + 1)); dirty.add(k);
}
function flush() { for (const k of dirty) world.setDynamicProperty(k, regions.get(k)); dirty.clear(); }
system.runInterval(flush, 100);

let stats = { chunks: 0, tnt: 0, skipped: 0 };

function get(dim, x, y, z) { try { return dim.getBlock({ x, y, z }); } catch { return undefined; } }

// returns 1 placed, 0 nothing to do, -1 not loaded
function doColumn(dim, x, z) {
  let b;
  try { b = dim.getTopmostBlock({ x, z }); } catch { return -1; }
  if (!b) return 0;
  for (let i = 0; i < 48 && b; i++) {
    const id = b.typeId;
    if (LIQUID.test(id) || b.isLiquid || b.isWaterlogged) return 0;
    if (GROUND.test(id)) break;
    b = b.below();
  }
  if (!b || !GROUND.test(b.typeId)) return 0;
  const t = b.below();
  if (!t || NEVER.test(t.typeId) || t.isLiquid || t.isWaterlogged) return 0;
  const { x: tx, y: ty, z: tz } = t.location;
  for (const [dx, dy, dz] of [[1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1], [0, -1, 0]]) {
    const n = get(dim, tx + dx, ty + dy, tz + dz);
    if (n && /lava/.test(n.typeId)) return 0;
  }
  try { t.setType(KIND_IDS[kindAt(x, z)]); return 1; } catch { return -1; }
}

function* chunkJob(dim, cx, cz) {
  // all four corners must be loaded, otherwise try again later
  for (const [x, z] of [[0, 0], [15, 0], [0, 15], [15, 15]]) {
    if (!get(dim, cx * 16 + x, 64, cz * 16 + z)) { pending.delete(`${cx},${cz}`); return; }
  }
  let placed = 0;
  for (let x = 0; x < 16; x++) {
    for (let z = 0; z < 16; z++) {
      const r = doColumn(dim, cx * 16 + x, cz * 16 + z);
      if (r === -1) { pending.delete(`${cx},${cz}`); return; }
      placed += r;
    }
    yield;
  }
  markDone(cx, cz);
  pending.delete(`${cx},${cz}`);
  stats.chunks++; stats.tnt += placed;
}

const pending = new Set();
let running = 0;
function queueChunk(dim, cx, cz) {
  const k = `${cx},${cz}`;
  if (pending.has(k) || running >= 4 || isDone(cx, cz)) return false;
  pending.add(k); running++;
  system.runJob((function* () { try { yield* chunkJob(dim, cx, cz); } finally { running--; } })());
  return true;
}

// around players, nearest chunks first
system.runInterval(() => {
  const dim = world.getDimension("overworld");
  for (const p of world.getPlayers()) {
    if (p.dimension.id !== "minecraft:overworld") continue;
    const pcx = Math.floor(p.location.x / 16), pcz = Math.floor(p.location.z / 16);
    for (let r = 0; r <= RADIUS; r++)
      for (let dx = -r; dx <= r; dx++)
        for (let dz = -r; dz <= r; dz++) {
          if (Math.max(Math.abs(dx), Math.abs(dz)) !== r) continue;
          queueChunk(dim, pcx + dx, pcz + dz);
        }
  }
}, 5);

// console helpers:
//   scriptevent boom:layer x1 z1 x2 z2   process an area (it must be loaded, e.g. by a ticking area)
//   scriptevent boom:probe x z           print the column top-down
//   scriptevent boom:layerstat
const areaJobs = [];
system.runInterval(() => {
  const dim = world.getDimension("overworld");
  for (const j of areaJobs) {
    for (let cx = j.cx1; cx <= j.cx2; cx++) for (let cz = j.cz1; cz <= j.cz2; cz++) {
      if (!isDone(cx, cz)) queueChunk(dim, cx, cz);
    }
  }
}, 5);
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  const a = ev.message.trim().split(/\s+/).map(Number);
  const dim = world.getDimension("overworld");
  if (ev.id === "boom:layer") {
    const j = { cx1: Math.floor(Math.min(a[0], a[2]) / 16), cz1: Math.floor(Math.min(a[1], a[3]) / 16),
      cx2: Math.floor(Math.max(a[0], a[2]) / 16), cz2: Math.floor(Math.max(a[1], a[3]) / 16) };
    areaJobs.push(j);
    console.warn(`[LAYER] area queued chunks ${j.cx1},${j.cz1}..${j.cx2},${j.cz2}`);
  } else if (ev.id === "boom:probe") {
    let b; try { b = dim.getTopmostBlock({ x: a[0], z: a[1] }); } catch (e) { console.warn(`[LAYER] probe unloaded`); return; }
    const out = [];
    for (let i = 0; i < 8 && b; i++) { out.push(`${b.location.y}:${b.typeId.replace("minecraft:", "")}`); b = b.below(); }
    console.warn(`[LAYER] probe ${a[0]} ${a[1]} kind=${kindAt(a[0], a[1])} ${out.join(" ")}`);
  } else if (ev.id === "boom:spawn") {
    const s = world.getDefaultSpawnLocation();
    console.warn(`[LAYER] spawn ${s.x} ${s.y} ${s.z}`);
  } else if (ev.id === "boom:layerstat") {
    let todo = 0;
    for (const j of areaJobs) for (let cx = j.cx1; cx <= j.cx2; cx++) for (let cz = j.cz1; cz <= j.cz2; cz++) if (!isDone(cx, cz)) todo++;
    console.warn(`[LAYER] chunks=${stats.chunks} tnt=${stats.tnt} running=${running} areaTodo=${todo}`);
  }
});
