// Claude Chat Bridge (v1.1)
// This server's script API has no chat event, so there are two other ways in:
//   (A) "where am I?":  the assistant runs `scriptevent claude:where` from the server console.
//       -> logs [CLAUDE-WHERE] [ {player, dim, pos, block, rot, look, gm}, ... ] for every online player.
//   (B) in-game request: an operator types  /c "build a tower here"   (or  /scriptevent claude:c build a tower here)
//       -> logs [CLAUDE] {player, dim, pos, block, rot, look, gm, text} and acknowledges in chat.
// Operator-only by command permission level. No network access: it only writes console lines and chat acknowledgements.
import { system, world, BlockPermutation, BlockVolume, CommandPermissionLevel, CustomCommandParamType, CustomCommandStatus } from "@minecraft/server";
import { TERR_B64 } from "./terrain_data.js";
import { TREES_B64 } from "./trees_data.js";
import { ROADS_B64 } from "./roads_data.js";
import { ROADS_OLD_B64 } from "./roads_old_data.js";
import "./trains.js";
import "./drain.js";
import "./signs.js";
import "./fauna.js";
import "./secrets.js";
import "./coaster.js";
import "./ship.js";
import "./audit.js";

const r1 = (n) => Math.round(n * 10) / 10;
const FACE = { Up: [0, 1, 0], Down: [0, -1, 0], North: [0, 0, -1], South: [0, 0, 1], East: [1, 0, 0], West: [-1, 0, 0] };

function describe(player) {
  const loc = player.location;
  const rot = player.getRotation();
  let look = null;
  try {
    const hit = player.getBlockFromViewDirection({ maxDistance: 150, includeLiquidBlocks: false });
    if (hit) {
      const b = hit.block.location;
      const o = FACE[hit.face] || [0, 0, 0];
      look = {
        x: b.x, y: b.y, z: b.z, face: hit.face, block: hit.block.typeId,
        next: { x: b.x + o[0], y: b.y + o[1], z: b.z + o[2] }, // the empty block just in front of the face you are looking at
      };
    }
  } catch (e) {
    look = null;
  }
  let gm = "?";
  try { gm = String(player.getGameMode()); } catch (e) {}
  return {
    player: player.name,
    dim: player.dimension.id,
    pos: { x: r1(loc.x), y: r1(loc.y), z: r1(loc.z) },
    block: { x: Math.floor(loc.x), y: Math.floor(loc.y), z: Math.floor(loc.z) },
    rot: { yaw: r1(rot.y), pitch: r1(rot.x) },
    look,
    gm,
  };
}

function handleRequest(player, text) {
  const msg = describe(player);
  msg.text = String(text);
  console.warn("[CLAUDE] " + JSON.stringify(msg));
  player.sendMessage("§7[Claude] got it — working on it...");
}

// ---- block scanner: lets the assistant "see" a region. `scriptevent claude:scan x1 y1 z1 x2 y2 z2`
// Logs one line per Y layer (north = top row, east = right): [CLAUDE-SCAN] y=<y> x1=<x1> z1=<z1> <row>|<row>|...
// then a legend mapping symbols to block ids (+ states for stairs/slabs/doors/etc.). Read-only.
const DETAIL = /stairs|slab|ladder|door|trapdoor|button|lantern|torch|fence_gate|chain|bed|banner|sign|chest|barrel|^rail$/;
const POOL = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789#%&*+=@$!~^;:<>/\\()[]{}-_";

function* scanJob(dim, x1, y1, z1, x2, y2, z2) {
  const syms = new Map();
  let n = 0, count = 0;
  const symFor = (key) => {
    let s = syms.get(key);
    if (!s) { s = POOL[n++] || "?"; syms.set(key, s); }
    return s;
  };
  for (let y = y1; y <= y2; y++) {
    const rows = [];
    for (let z = z1; z <= z2; z++) {
      let row = "";
      for (let x = x1; x <= x2; x++) {
        let ch = "?";
        try {
          const b = dim.getBlock({ x, y, z });
          if (b) {
            const id = b.typeId.replace("minecraft:", "");
            if (id === "air") ch = ".";
            else {
              let key = id;
              if (DETAIL.test(id)) {
                const st = b.permutation.getAllStates();
                key += "[" + Object.entries(st).map(([k, v]) => k.replace("minecraft:", "") + "=" + v).join(",") + "]";
              }
              ch = symFor(key);
            }
          }
        } catch (e) {
          ch = "?";
        }
        row += ch;
        if (++count % 400 === 0) yield;
      }
      rows.push(row);
    }
    console.warn("[CLAUDE-SCAN] y=" + y + " x1=" + x1 + " z1=" + z1 + " " + rows.join("|"));
  }
  const legend = {};
  for (const [k, s] of syms) legend[s] = k;
  console.warn("[CLAUDE-SCAN] legend " + JSON.stringify(legend));
  console.warn("[CLAUDE-SCAN] done " + x1 + " " + y1 + " " + z1 + " " + x2 + " " + y2 + " " + z2);
}

function startScan(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 6 || a.slice(0, 6).some((v) => !Number.isFinite(v))) {
    console.warn("[CLAUDE-SCAN] error usage: scriptevent claude:scan x1 y1 z1 x2 y2 z2");
    return;
  }
  const x1 = Math.min(a[0], a[3]), x2 = Math.max(a[0], a[3]);
  const y1 = Math.min(a[1], a[4]), y2 = Math.max(a[1], a[4]);
  const z1 = Math.min(a[2], a[5]), z2 = Math.max(a[2], a[5]);
  const vol = (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1);
  if (vol > 80000) {
    console.warn("[CLAUDE-SCAN] error region too big (" + vol + " blocks, max 80000)");
    return;
  }
  system.runJob(scanJob(world.getDimension("overworld"), x1, y1, z1, x2, y2, z2));
}


// ================= HMAP: read-only surface survey. `scriptevent claude:hmap x1 z1 x2 z2 step` (chunks must be loaded) =================
// One line per sampled row: [CLAUDE-HMAP] z=<z> x1=<x1> step=<s> <y,y,y,...>|<class chars>   (class: g grass, d dirt, s stone family, n sand, v gravel, w water top, i snow/ice, c clay, o other, ? unloaded)
const HM_SKIP = /leaves|_log$|_wood$|vine|^short_grass$|^tall_grass$|fern|dandelion|poppy|bluet|cornflower|daisy|allium|azalea|bush|mushroom|snow_layer|lily|sapling|tulip|orchid|rose|peony|lilac|sunflower|carpet|sweet_berry|torch|cherry_petals|pink_petals|leaf_litter/;
function hmClass(id) {
  if (/^(grass_block|grass_path|dirt_path|mycelium)$/.test(id)) return "g";
  if (/dirt|podzol|mud|rooted|farmland/.test(id)) return "d";
  if (/water/.test(id)) return "w";
  if (/sand/.test(id)) return "n";
  if (/gravel/.test(id)) return "v";
  if (/snow|ice/.test(id)) return "i";
  if (/clay/.test(id)) return "c";
  if (/stone|andesite|diorite|granite|tuff|deepslate|calcite|basalt|bedrock/.test(id)) return "s";
  return "o";
}
function* hmapJob(dim, x1, z1, x2, z2, step) {
  let count = 0;
  for (let z = z1; z <= z2; z += step) {
    const ys = [], cs = [];
    for (let x = x1; x <= x2; x += step) {
      let y = -999, c = "?";
      try {
        let b = dim.getTopmostBlock({ x, z });
        let guard = 0;
        while (b && guard++ < 48 && HM_SKIP.test(b.typeId.replace("minecraft:", ""))) b = b.below();
        if (b) { y = b.y; c = hmClass(b.typeId.replace("minecraft:", "")); }
      } catch (e) { y = -999; c = "?"; }
      ys.push(y); cs.push(c);
      if (++count % 200 === 0) yield;
    }
    console.warn("[CLAUDE-HMAP] z=" + z + " x1=" + x1 + " step=" + step + " " + ys.join(",") + "|" + cs.join(""));
  }
  console.warn("[CLAUDE-HMAP] done " + x1 + " " + z1 + " " + x2 + " " + z2);
}
function startHmap(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 5 || a.slice(0, 5).some((v) => !Number.isFinite(v)) || a[4] < 1) {
    console.warn("[CLAUDE-HMAP] error usage: scriptevent claude:hmap x1 z1 x2 z2 step");
    return;
  }
  system.runJob(hmapJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3]), a[4]));
}

// ================= TERRAIN: builds the world heightfield (terrain_data.js) column by column inside a rectangle =================
// `scriptevent claude:terrain x1 z1 x2 z2` (the caller loads the chunks first). e = surface height relative to the old flat ground y63.
const T_X0 = -288, T_Z0 = -224, T_NX = 560, T_NZ = 448;
let TERR = null;
function terrLoad() {
  if (TERR) return;
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const map = new Int16Array(128); for (let i = 0; i < 64; i++) map[A.charCodeAt(i)] = i;
  const s = TERR_B64, out = new Int8Array(T_NX * T_NZ);
  let o = 0;
  for (let i = 0; i < s.length && o < out.length; i += 4) {
    const n = (map[s.charCodeAt(i)] << 18) | (map[s.charCodeAt(i + 1)] << 12) | (map[s.charCodeAt(i + 2)] << 6) | map[s.charCodeAt(i + 3)];
    if (o < out.length) out[o++] = (n >> 16) & 255;
    if (o < out.length) out[o++] = (n >> 8) & 255;
    if (o < out.length) out[o++] = n & 255;
  }
  TERR = out;
}
function terrE(x, z) { return (x < T_X0 || z < T_Z0 || x >= T_X0 + T_NX || z >= T_Z0 + T_NZ) ? 0 : TERR[(x - T_X0) * T_NZ + (z - T_Z0)]; }
function colFill(dim, x, ya, yb, z, id) {
  if (yb < ya) return;
  if (dim.fillBlocks) dim.fillBlocks(new BlockVolume({ x, y: ya, z }, { x, y: yb, z }), id);
  else dim.runCommand("fill " + x + " " + ya + " " + z + " " + x + " " + yb + " " + z + " " + id.replace("minecraft:", ""));
}
function terrainCol(dim, x, z) {
  const e = terrE(x, z);
  const sl = Math.max(Math.abs(e - terrE(x + 1, z)), Math.abs(e - terrE(x - 1, z)), Math.abs(e - terrE(x, z + 1)), Math.abs(e - terrE(x, z - 1)));
  let nearWater = false;
  if (e >= 0 && e <= 2) for (let dx = -2; dx <= 2 && !nearWater; dx++) for (let dz = -2; dz <= 2; dz++) if (terrE(x + dx, z + dz) <= -1) { nearWater = true; break; }
  terrainColE(dim, x, z, e, sl, nearWater, false);
}
function terrainColE(dim, x, z, e, sl, nearWater, force) {
    const top = 63 + e;
    const h = (((x * 73856093) ^ (z * 19349663)) >>> 0) % 100;
    let surf, sub = "minecraft:dirt";
    if (e <= -1) { surf = (e >= -9 || h < 70) ? "minecraft:sand" : "minecraft:gravel"; sub = "minecraft:sand"; if (e <= -3 && h < 8) surf = "minecraft:clay"; }
    else if (nearWater && e <= 2) { surf = "minecraft:sand"; sub = "minecraft:sand"; }
    else if (e >= 82) { surf = "minecraft:snow"; sub = "minecraft:stone"; if (h < 70) surf = "minecraft:snow"; }
    else if (e >= 58 || sl >= 4) { surf = h < 55 ? "minecraft:stone" : h < 75 ? "minecraft:andesite" : h < 90 ? "minecraft:tuff" : "minecraft:cobblestone"; sub = "minecraft:stone"; }
    else surf = "minecraft:grass_block";
    if (e > 0) {
      const dirtTop = top - 1, dirtBot = (sub === "minecraft:dirt") ? top - 3 : top;
      colFill(dim, x, 64, Math.min(top - 1, (sub === "minecraft:dirt") ? top - 4 : top - 1), z, "minecraft:stone");
      if (sub !== "minecraft:stone" || surf === "minecraft:sand") colFill(dim, x, Math.max(64, dirtBot), dirtTop, z, sub);
      colFill(dim, x, top, top, z, surf);       // NB: Bedrock's full snow block is "minecraft:snow"
    } else if (e === 0) {
      if (force || surf !== "minecraft:grass_block") colFill(dim, x, 63, 63, z, surf);
    } else {
      colFill(dim, x, top + 1, 63, z, "minecraft:air");
      colFill(dim, x, top - 2, top, z, surf === "minecraft:clay" ? "minecraft:clay" : surf);
      colFill(dim, x, top + 1, 62, z, "minecraft:water");
    }
}
function* terrainJob(dim, x1, z1, x2, z2) {
  terrLoad();
  let cols = 0, n = 0;
  for (let x = x1; x <= x2; x++) for (let z = z1; z <= z2; z++) {
    terrainCol(dim, x, z);
    cols++;
    if (++n % 160 === 0) yield;
  }
  console.warn("[CLAUDE-TERRAIN] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " cols=" + cols);
}
function startTerrain(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-TERRAIN] usage: claude:terrain x1 z1 x2 z2"); return; }
  system.runJob(terrainJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])));
}



// ================= SKIRT: eases the designed terrain into the natural world outside the build area (no more cliffs along the border) =================
// `scriptevent claude:skirt x1 z1 x2 z2` (chunks loaded by the caller).  Height at distance d outside the rectangle = nat + (edge - nat) * smoothstep(1 - d/SK_D),
// where nat = the natural surface read live from the world and edge = the designed height at the nearest border column (smoothed along the border).
const SK_D = 96;
function skDist(x, z) {
  const X1 = T_X0 + T_NX - 1, Z1 = T_Z0 + T_NZ - 1;
  const dx = x < T_X0 ? T_X0 - x : x > X1 ? x - X1 : 0, dz = z < T_Z0 ? T_Z0 - z : z > Z1 ? z - Z1 : 0;
  return Math.hypot(dx, dz);
}
function skEdge(x, z) {
  const X1 = T_X0 + T_NX - 1, Z1 = T_Z0 + T_NZ - 1;
  const cx = Math.max(T_X0, Math.min(X1, x)), cz = Math.max(T_Z0, Math.min(Z1, z));
  const vx = x < T_X0 || x > X1, vz = z < T_Z0 || z > Z1;
  let s = 0, n = 0;
  for (let k = -10; k <= 10; k++) {
    const ex = Math.max(T_X0, Math.min(X1, cx + (vz ? k : 0))), ez = Math.max(T_Z0, Math.min(Z1, cz + (vx ? k : 0)));
    s += terrE(ex, ez); n++;
  }
  return 63 + s / n;
}
function natTop(dim, x, z) {
  try {
    let b = dim.getTopmostBlock({ x, z }), g = 0;
    while (b && g++ < 48 && HM_SKIP.test(b.typeId.replace("minecraft:", ""))) b = b.below();
    return b ? b.y : null;
  } catch (e) { return null; }
}
function* skirtJob(dim, x1, z1, x2, z2) {
  terrLoad();
  const W = x2 - x1 + 3, Hh = z2 - z1 + 3;
  const nat = new Int16Array(W * Hh), H = new Int16Array(W * Hh);
  let n = 0, bad = 0;
  for (let z = z1 - 1; z <= z2 + 1; z++) for (let x = x1 - 1; x <= x2 + 1; x++) {
    const k = (z - z1 + 1) * W + (x - x1 + 1), d = skDist(x, z);
    let nt = d > 0 ? natTop(dim, x, z) : null;
    if (d > 0 && nt === null) { bad++; nt = 63; }
    nat[k] = nt === null ? 63 : nt;
    if (d <= 0) H[k] = 63 + terrE(x, z);
    else if (d >= SK_D) H[k] = nat[k];
    else { const u = 1 - d / SK_D, w = u * u * (3 - 2 * u); H[k] = Math.round(nat[k] + (skEdge(x, z) - nat[k]) * w); }
    if (++n % 120 === 0) yield;
  }
  let cols = 0, changed = 0;
  for (let z = z1; z <= z2; z++) for (let x = x1; x <= x2; x++) {
    const d = skDist(x, z);
    if (d <= 0 || d >= SK_D) continue;
    const k = (z - z1 + 1) * W + (x - x1 + 1), h = H[k], nn = nat[k];
    cols++;
    if (Math.abs(h - nn) < 1) continue;
    const sl = Math.max(Math.abs(h - H[k - 1]), Math.abs(h - H[k + 1]), Math.abs(h - H[k - W]), Math.abs(h - H[k + W]));
    const clearTop = Math.min(310, Math.max(h, nn) + 26);
    if (clearTop > h) colFill(dim, x, h + 1, clearTop, z, "minecraft:air");
    terrainColE(dim, x, z, h - 63, sl, false, true);
    changed++;
    if (++n % 40 === 0) yield;
  }
  console.warn("[CLAUDE-SKIRT] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " cols=" + cols + " changed=" + changed + " unreadable=" + bad);
}
function startSkirt(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-SKIRT] usage: claude:skirt x1 z1 x2 z2"); return; }
  system.runJob(skirtJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])));
}


// SKIRT TREES: after the skirt has been built on ALL tiles, plants woods + meadow cover on bare grass inside the blend zone. `scriptevent claude:skirttrees x1 z1 x2 z2`
function hash2(ix, iz, seed) { let h = (Math.imul(ix, 374761393) + Math.imul(iz, 668265263) + Math.imul(seed, 1442695041)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vnoise(x, z, s, seed) {
  const fx = x / s, fz = z / s, ix = Math.floor(fx), iz = Math.floor(fz), tx = fx - ix, tz = fz - iz, sx = tx * tx * (3 - 2 * tx), sz = tz * tz * (3 - 2 * tz);
  const a = hash2(ix, iz, seed), b = hash2(ix + 1, iz, seed), c = hash2(ix, iz + 1, seed), d = hash2(ix + 1, iz + 1, seed);
  return a + (b - a) * sx + (c - a) * sz + (a - b - c + d) * sx * sz;
}
function* skirtTreesJob(dim, x1, z1, x2, z2) {
  const FL = ["minecraft:dandelion", "minecraft:poppy", "minecraft:azure_bluet", "minecraft:cornflower", "minecraft:oxeye_daisy", "minecraft:red_tulip", "minecraft:allium"];
  let n = 0, trees = 0, cover = 0;
  for (let x = x1; x <= x2; x++) for (let z = z1; z <= z2; z++) {
    const d = skDist(x, z);
    if (d < 1 || d >= SK_D * 0.92) continue;
    let b = null;
    try { b = dim.getTopmostBlock({ x, z }); } catch (e) { b = null; }
    if (++n % 150 === 0) yield;
    if (!b || b.typeId !== "minecraft:grass_block") continue;
    const top = b.y, e = top - 63, h = ((((x * 2654435761) ^ (z * 40503)) >>> 0) % 1000);
    if (e < 1 || e > 55) continue;
    if (x % 3 === 0 && z % 3 === 0) {
      const fn = 0.7 * vnoise(x, z, 70, 61) + 0.3 * vnoise(x, z, 26, 62), p = Math.max(0, Math.min(0.85, 0.18 + 1.1 * (fn - 0.5)));
      if (h / 1000 < p) {
        const nsp = vnoise(x, z, 40, 63), nbi = vnoise(x, z, 33, 64), r = hash2(x, z, 9);
        let sp, ht;
        if (e > 26 || nsp < 0.28) { sp = 2; ht = 7 + Math.floor(r * 8); } else if (nbi > 0.68) { sp = 1; ht = 6 + Math.floor(r * 4); } else { sp = 0; ht = 4 + Math.floor(r * 4); }
        try { buildTree(dim, x, z, sp, ht, top); trees++; } catch (err) { console.warn("[CLAUDE-SKIRTTREES] tree error " + x + "," + z + ": " + err); }
        yield; continue;
      }
    }
    let id = null;
    if (h < 120) id = "minecraft:short_grass"; else if (h < 140) id = FL[(h * 7) % FL.length];
    if (id) { dim.fillBlocks(vol(x, top + 1, z, x, top + 1, z), id, AIR_ONLY); cover++; }
  }
  console.warn("[CLAUDE-SKIRTTREES] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " trees=" + trees + " cover=" + cover);
}
function startSkirtTrees(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-SKIRTTREES] usage: claude:skirttrees x1 z1 x2 z2"); return; }
  system.runJob(skirtTreesJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])));
}

// ================= TREES + GROUND COVER: `scriptevent claude:trees x1 z1 x2 z2`  (data: trees_data.js; caller loads the chunks) =================
let TREES = null;
function treesLoad() {
  if (TREES) return;
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const map = new Int16Array(128); for (let i = 0; i < 64; i++) map[A.charCodeAt(i)] = i;
  const s = TREES_B64, bytes = [];
  for (let i = 0; i < s.length; i += 4) {
    const n = (map[s.charCodeAt(i)] << 18) | (map[s.charCodeAt(i + 1)] << 12) | (map[s.charCodeAt(i + 2)] << 6) | map[s.charCodeAt(i + 3)];
    bytes.push((n >> 16) & 255, (n >> 8) & 255, n & 255);
  }
  const out = [];
  for (let i = 0; i + 5 < bytes.length; i += 6) {
    let x = bytes[i] | (bytes[i + 1] << 8); if (x > 32767) x -= 65536;
    let z = bytes[i + 2] | (bytes[i + 3] << 8); if (z > 32767) z -= 65536;
    out.push([x, z, bytes[i + 4], bytes[i + 5]]);
  }
  TREES = out;
}
const AIR_ONLY = { blockFilter: { includeTypes: ["minecraft:air"] } };
function leaf(id) { return BlockPermutation.resolve(id, { persistent_bit: true, update_bit: false }); }
function vol(x1, y1, z1, x2, y2, z2) { return new BlockVolume({ x: x1, y: y1, z: z1 }, { x: x2, y: y2, z: z2 }); }
function fillLeaves(dim, perm, x1, y, z1, x2, z2) { dim.fillBlocks(vol(x1, y, z1, x2, y, z2), perm, AIR_ONLY); }
function disc(dim, perm, cx, y, cz, r) {            // rounded square layer of radius r
  if (r <= 0) { fillLeaves(dim, perm, cx, y, cz, cx, cz); return; }
  if (r === 1) { fillLeaves(dim, perm, cx - 1, y, cz - 1, cx + 1, cz + 1); return; }
  fillLeaves(dim, perm, cx - r, y, cz - (r - 1), cx + r, cz + (r - 1)); fillLeaves(dim, perm, cx - (r - 1), y, cz - r, cx + (r - 1), cz + r);
}
function buildTree(dim, x, z, sp, h, gy) {
  const y0 = (gy !== undefined) ? gy : 63 + terrE(x, z);
  const log = ["minecraft:oak_log", "minecraft:birch_log", "minecraft:spruce_log", "minecraft:mangrove_log"][sp];
  if (sp === 3) {                                                   // giant redwood: 3x3 trunk with a flared base and a tall conical crown
    dim.fillBlocks(vol(x - 1, y0 + 1, z - 1, x + 1, y0 + h, z + 1), log);
    dim.fillBlocks(vol(x - 2, y0 + 1, z - 1, x + 2, y0 + 3, z + 1), log); dim.fillBlocks(vol(x - 1, y0 + 1, z - 2, x + 1, y0 + 3, z + 2), log);
    const L = leaf("minecraft:spruce_leaves"), R = Math.min(7, 3 + Math.floor(h / 14)), base = Math.floor(h * 0.42);
    for (let yy = y0 + base; yy <= y0 + h + 3; yy++) {
      const t = y0 + h + 3 - yy;
      disc(dim, L, x, yy, z, Math.min(R, Math.floor(t / 2.8) + (t % 4 === 0 ? 1 : 0) + 1));
    }
    for (let k = 0; k < 4; k++) { const fx = x + (k % 2 ? 4 : -4), fz = z + (k < 2 ? 4 : -4); if (terrE(fx, fz) >= 1) dim.fillBlocks(vol(fx, 64 + terrE(fx, fz), fz, fx, 64 + terrE(fx, fz), fz), "minecraft:fern", AIR_ONLY); }
    return;
  }
  dim.fillBlocks(vol(x, y0 + 1, z, x, y0 + h, z), log);
  if (sp === 2) {                                                    // spruce: cone
    const L = leaf("minecraft:spruce_leaves"), R = Math.max(2, Math.floor(h / 3.2));
    for (let yy = y0 + 3; yy <= y0 + h + 2; yy++) { const t = y0 + h + 2 - yy; disc(dim, L, x, yy, z, Math.min(R, Math.floor(t / 2) + (t > 0 ? 1 : 0))); }
  } else {                                                           // oak / birch: rounded crown
    const L = leaf(sp === 0 ? "minecraft:oak_leaves" : "minecraft:birch_leaves"), r = sp === 0 ? 2 : 2, top = y0 + h;
    disc(dim, L, x, top - 2, z, r); disc(dim, L, x, top - 1, z, r); disc(dim, L, x, top, z, r - (sp === 1 ? 1 : 0) || 1); disc(dim, L, x, top + 1, z, 1); disc(dim, L, x, top + 2, z, 0);
  }
}
function* treesJob(dim, x1, z1, x2, z2) {
  terrLoad(); treesLoad();
  let n = 0, placed = 0;
  for (const [x, z, sp, h] of TREES) {
    if (x < x1 || x > x2 || z < z1 || z > z2) continue;
    try { buildTree(dim, x, z, sp, h); placed++; } catch (e) { console.warn("[CLAUDE-TREES] tree error at " + x + "," + z + ": " + e); }
    if (++n % 6 === 0) yield;
  }
  const FL = ["minecraft:dandelion", "minecraft:poppy", "minecraft:azure_bluet", "minecraft:cornflower", "minecraft:oxeye_daisy", "minecraft:red_tulip", "minecraft:allium"];
  let c = 0;
  for (let x = x1; x <= x2; x++) for (let z = z1; z <= z2; z++) {            // meadow ground cover on plain grass
    const e = terrE(x, z);
    if (e < 1 || e > 55) continue;
    const sl = Math.max(Math.abs(e - terrE(x + 1, z)), Math.abs(e - terrE(x - 1, z)), Math.abs(e - terrE(x, z + 1)), Math.abs(e - terrE(x, z - 1)));
    if (sl >= 4) continue;
    if (e <= 2) { let w = false; for (let dx = -2; dx <= 2 && !w; dx++) for (let dz = -2; dz <= 2; dz++) if (terrE(x + dx, z + dz) <= -1) { w = true; break; } if (w) continue; }
    const h = (((x * 2654435761) ^ (z * 40503)) >>> 0) % 1000;
    let id = null;
    if (h < 120) id = "minecraft:short_grass"; else if (h < 140) id = FL[(h * 7) % FL.length];
    if (id) { dim.fillBlocks(vol(x, 64 + e, z, x, 64 + e, z), id, AIR_ONLY); }
    if (++c % 300 === 0) yield;
  }
  console.warn("[CLAUDE-TREES] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " trees=" + placed);
}
function startTrees(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-TREES] usage: claude:trees x1 z1 x2 z2"); return; }
  system.runJob(treesJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])));
}


// ================= ROADS + RAILS: `scriptevent claude:roads x1 z1 x2 z2` (data: roads_data.js, 7 bytes/column) =================
let ROADS = null;
function parseRoads(s) {
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const map = new Int16Array(128); for (let i = 0; i < 64; i++) map[A.charCodeAt(i)] = i;
  const b = [];
  for (let i = 0; i < s.length; i += 4) { const n = (map[s.charCodeAt(i)] << 18) | (map[s.charCodeAt(i + 1)] << 12) | (map[s.charCodeAt(i + 2)] << 6) | map[s.charCodeAt(i + 3)]; b.push((n >> 16) & 255, (n >> 8) & 255, n & 255); }
  const out = [];
  for (let i = 0; i + 6 < b.length; i += 7) { let x = b[i] | (b[i + 1] << 8); if (x > 32767) x -= 65536; let z = b[i + 2] | (b[i + 3] << 8); if (z > 32767) z -= 65536; out.push([x, z, b[i + 4], b[i + 5], b[i + 6]]); }
  return out;
}
function roadsLoad() { if (!ROADS) ROADS = parseRoads(ROADS_B64); }
let ROADS_OLD = null;
function roadsOldLoad() { if (!ROADS_OLD) ROADS_OLD = parseRoads(ROADS_OLD_B64); }
const ROAD_SURF = ["grass_block", "dirt_path", "gravel", "gray_concrete", "black_concrete", "yellow_concrete", "white_concrete", "stone_bricks", "gravel", "gravel", "stone_bricks", "stone_bricks", "stone_bricks", "stone_bricks", "stone_bricks", "stone_bricks",
  "polished_andesite", "polished_andesite", "polished_andesite", "polished_andesite", "polished_blackstone", "polished_blackstone", "polished_blackstone", "polished_blackstone", "cobblestone", "cobblestone", "cobblestone", "cobblestone"];
// road steps (types 16..27) are stair blocks: 16-19 gray road, 20-23 highway, 24-27 lane; direction = side the stair ascends toward (E0 W1 S2 N3)
const ROAD_STAIRS = ["polished_andesite_stairs", "polished_blackstone_stairs", "cobblestone_stairs"];
// tunnels (types 28..39): 28-31 rail interior (lateral cell k = t-28), 32 rail wall, 33 portal wing, 34-38 road interior (k = t-34), 39 road wall; flag bit 0x40 = portal headwall cell.
// Cross-section: rail 7 wide x 7 high, road 9 wide x 7 high, arched ceiling, stone-brick lining one block thick, lanterns on the arch shoulders.
const TUN_H_RAIL = [7, 7, 6, 5], TUN_H_ROAD = [7, 7, 6, 6, 5];
function tunnelFloor(t, k) { return t <= 31 ? "minecraft:gravel" : (k <= 2 ? "minecraft:gray_concrete" : "minecraft:polished_andesite"); }
function tunnelCol(dim, x, z, y, t, flag, nt) {
  const portal = (flag & 0x40) !== 0, top = Math.min(nt + 1, y + 10);
  if (t === 32 || t === 33 || t === 39) { colFill(dim, x, y - 1, portal ? Math.max(top, y + 7) : y + 7, z, "minecraft:stone_bricks"); return; }
  const rail = t <= 31, k = rail ? t - 28 : t - 34, H = (rail ? TUN_H_RAIL : TUN_H_ROAD)[k];
  colFill(dim, x, y - 1, y - 1, z, "minecraft:stone_bricks");
  colFill(dim, x, y, y, z, tunnelFloor(t, k));
  colFill(dim, x, y + 1, y + H, z, "minecraft:air");
  colFill(dim, x, y + H + 1, portal ? Math.max(top, y + H + 1) : y + H + 1, z, "minecraft:stone_bricks");
  if (!portal && k === (rail ? 2 : 3) && (((x + 2 * z) % 9) + 9) % 9 === 0) dim.fillBlocks(vol(x, y + H, z, x, y + H, z), BlockPermutation.resolve("minecraft:lantern", { hanging: true }));
}
function* roadsJob(dim, x1, z1, x2, z2, metro) {   // metro: re-lay road/rail/bridge columns only OUTSIDE the Metro Central circle (R76 around (-8,0)) - used after the Metro tiles went down
  terrLoad(); roadsLoad();
  let n = 0, cols = 0, rails = 0;
  for (const [x, z, y, t, flag] of ROADS) {
    if (x < x1 || x > x2 || z < z1 || z > z2) continue;
    if (metro && (t === 0 || Math.hypot(x + 8, z) <= 76)) continue;
    const nt = 63 + terrE(x, z), surf = "minecraft:" + ROAD_SURF[t], rd = flag & 0x3f;
    if (t >= 28 && t <= 39) {
      tunnelCol(dim, x, z, y, t, flag, nt);
    } else if (t === 9) {                                           // (old v2 tunnel floor - only inside the Metro Central circle)
      colFill(dim, x, y - 1, y - 1, z, "minecraft:stone_bricks"); colFill(dim, x, y, y, z, "minecraft:gravel"); colFill(dim, x, y + 1, y + 5, z, "minecraft:air");
      colFill(dim, x, y + 6, y + 6, z, "minecraft:stone_bricks");
    } else if (t === 10) {                                          // (old tunnel wall)
      colFill(dim, x, y - 1, y + 6, z, "minecraft:stone_bricks");
    } else if (t === 7 || t === 13 || t === 14) {                  // bridge deck / railing / pier
      if (t === 14) { colFill(dim, x, Math.min(nt, y - 1), y, z, "minecraft:stone_bricks"); }
      else { colFill(dim, x, y, y, z, "minecraft:stone_bricks"); colFill(dim, x, y + 1, y + 5, z, "minecraft:air"); if (t === 13) colFill(dim, x, y + 1, y + 1, z, "minecraft:iron_bars"); }
    } else {                                                        // graded surface: fill up to it or cut down to it
      if (y > nt) colFill(dim, x, nt + 1, y - 1, z, "minecraft:dirt");
      else if (y < nt) colFill(dim, x, y + 1, nt + 12, z, "minecraft:air");
      if (metro) {                                                  // the Metro tiles flattened the ground to y63 here: support the surface down to the real ground (gravel would otherwise fall)
        for (let yy = y - 1; yy >= y - 10; yy--) { const bb = dim.getBlock({ x, y: yy, z }); if (!bb || (bb.typeId !== "minecraft:air" && !bb.isLiquid)) break; colFill(dim, x, yy, yy, z, "minecraft:dirt"); }
      }
      if (t >= 16 && t <= 27) dim.fillBlocks(vol(x, y, z, x, y, z), BlockPermutation.resolve("minecraft:" + ROAD_STAIRS[Math.floor((t - 16) / 4)], { weirdo_direction: (t - 16) % 4, upside_down_bit: false }));
      else colFill(dim, x, y, y, z, surf);
      if (rd === 0) colFill(dim, x, y + 1, y + 3, z, "minecraft:air");
      else colFill(dim, x, y + 2, y + 5, z, "minecraft:air");        // headroom over a rail
    }
    if (rd > 0) { dim.fillBlocks(vol(x, y + 1, z, x, y + 1, z), BlockPermutation.resolve("minecraft:rail", { rail_direction: rd - 1 })); rails++; }
    cols++;
    if (++n % 120 === 0) yield;
  }
  console.warn("[CLAUDE-ROADS] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " cols=" + cols + " rails=" + rails);
}
// RESTORE: puts the natural terrain back on every column of the OLD road/rail data (roads_old_data.js) in a rectangle (not inside the Metro Central circle).
// `scriptevent claude:restore x1 z1 x2 z2`; run on all tiles BEFORE claude:roads places the new alignment.
function* restoreJob(dim, x1, z1, x2, z2) {
  terrLoad(); roadsOldLoad();
  let n = 0, cols = 0;
  for (const [x, z, y, t] of ROADS_OLD) {
    if (x < x1 || x > x2 || z < z1 || z > z2) continue;
    if (Math.hypot(x + 8, z) <= 76) continue;
    const nt = 63 + terrE(x, z), top = Math.max(nt, y + 8);
    if (top > nt) colFill(dim, x, nt + 1, top, z, "minecraft:air");
    terrainCol(dim, x, z);
    cols++;
    if (++n % 80 === 0) yield;
  }
  console.warn("[CLAUDE-RESTORE] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " cols=" + cols);
}
function startRestore(msg) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-RESTORE] usage: claude:restore x1 z1 x2 z2"); return; }
  system.runJob(restoreJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])));
}

// ================= CHECK: verifies the road data against the world. `scriptevent claude:check x1 z1 x2 z2` (new data) / `claude:checkold x1 z1 x2 z2` (old corridors must be gone) =================
function expectedBlock(t) {
  if (t >= 28 && t <= 31) return "minecraft:gravel";
  if (t >= 34 && t <= 36) return "minecraft:gray_concrete";
  if (t === 37 || t === 38) return "minecraft:polished_andesite";
  if (t === 32 || t === 33 || t === 39) return "minecraft:stone_bricks";
  if (t === 9) return "minecraft:gravel";
  if (t === 7 || t === 10 || t === 13 || t === 14) return "minecraft:stone_bricks";
  if (t >= 16 && t <= 27) return "minecraft:" + ROAD_STAIRS[Math.floor((t - 16) / 4)];
  return "minecraft:" + ROAD_SURF[t];
}
function* checkJob(dim, x1, z1, x2, z2, old) {
  terrLoad(); roadsLoad(); if (old) roadsOldLoad();
  const newKeys = new Set(); if (old) for (const [x, z] of ROADS) newKeys.add(x * 100000 + z);
  let n = 0, tested = 0, bad = 0, clrBad = 0, ex = []; const kinds = {};
  for (const [x, z, y, t, flag] of (old ? ROADS_OLD : ROADS)) {
    if (x < x1 || x > x2 || z < z1 || z > z2) continue;
    if (old && (Math.hypot(x + 8, z) <= 76 || newKeys.has(x * 100000 + z))) continue;
    let b = null, r = null;
    const rd = flag & 0x3f; let clr = null;
    try { b = dim.getBlock({ x, y, z }); if (rd > 0 || (!old && t !== 0 && t < 28)) r = dim.getBlock({ x, y: y + 1, z }); if (!old && t >= 28 && t <= 38 && (flag & 0x40) === 0) { const k = t <= 31 ? t - 28 : t - 34, H = (t <= 31 ? TUN_H_RAIL : TUN_H_ROAD)[k]; for (let q = 2; q <= H && !clr; q++) { const cb = dim.getBlock({ x, y: y + q, z }); if (cb && cb.typeId !== "minecraft:air") clr = cb; } } } catch (e) { b = null; }
    if (!b) continue;
    tested++;
    let wrong;
    if (old) {                                                       // an old road-specific block must not still be here
      const id = b.typeId; wrong = /concrete$|^minecraft:stone_bricks$/.test(id) && t !== 0 && t !== 2 && t !== 1 || (r && r.typeId === "minecraft:rail");
    } else {
      wrong = b.typeId !== expectedBlock(t) || (rd > 0 && !(r && r.typeId === "minecraft:rail"));
      if (!wrong && rd === 0 && r && t !== 0 && t < 28 && t !== 7 && t !== 13 && t !== 14 && !(t >= 16 && t <= 27 && false) && r.typeId !== "minecraft:air" && !/grass|fern|flower|dandelion|poppy|tulip|allium|azure|cornflower|daisy|snow_layer/.test(r.typeId)) { wrong = true; clrBad++; }
      if (!wrong && clr) { wrong = true; clrBad++; }
    }
    if (wrong) { bad++; const kk = "t" + t + (clr && b.typeId === expectedBlock(t) ? " blocked:" + clr.typeId.replace("minecraft:", "") : " got:" + b.typeId.replace("minecraft:", "")); kinds[kk] = (kinds[kk] || 0) + 1; if (ex.length < 6) ex.push(x + "," + y + "," + z + " " + kk); }
    if (++n % 150 === 0) yield;
  }
  console.warn("[CLAUDE-" + (old ? "CHECKOLD" : "CHECK") + "] done " + x1 + " " + z1 + " " + x2 + " " + z2 + " " + (old ? "old" : "new") + " tested=" + tested + " bad=" + bad + " blocked_above=" + clrBad + " kinds=" + JSON.stringify(Object.entries(kinds).sort((p, q) => q[1] - p[1]).slice(0, 8)) + " " + JSON.stringify(ex));
}
function startCheck(msg, old) {
  const a = String(msg).trim().split(/\s+/).map(Number);
  if (a.length < 4 || a.some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-CHECK] usage: claude:check x1 z1 x2 z2"); return; }
  system.runJob(checkJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3]), old));
}
function startRoads(msg) {
  const a = String(msg).trim().split(/\s+/).map((v) => v === "metro" ? "metro" : Number(v));
  if (a.length < 4 || a.slice(0, 4).some((v) => !Number.isFinite(v))) { console.warn("[CLAUDE-ROADS] usage: claude:roads x1 z1 x2 z2"); return; }
  system.runJob(roadsJob(world.getDimension("overworld"), Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3]), a[4] === "metro"));
}


// ================= CMP: block-by-block comparison of a pack structure against the world. `scriptevent claude:cmp <structure id> x y z [fix]`
// Reports every block (not "void") that differs from the structure placed at x y z; with `fix` it also writes the structure's block there.
function* cmpJob(dim, id, ox, oy, oz, fix) {
  let s = null;
  try { s = world.structureManager.get(id); } catch (e) { console.warn("[CLAUDE-CMP] error get " + id + ": " + e); return; }
  if (!s) { console.warn("[CLAUDE-CMP] error structure not found " + id); return; }
  const sz = s.size; let n = 0, tested = 0, bad = 0, unl = 0, voids = 0, fixed = 0; const kinds = {}, ex = [], bins = {}, unlc = {};
  for (let k = 0; k < sz.z; k++) for (let i = 0; i < sz.x; i++) for (let j = 0; j < sz.y; j++) {
    let ep = null;
    try { ep = s.getBlockPermutation({ x: i, y: j, z: k }); } catch (e) { ep = null; }
    if (!ep) { voids++; continue; }
    let ab = null;
    try { ab = dim.getBlock({ x: ox + i, y: oy + j, z: oz + k }); } catch (e) { ab = null; }
    if (!ab) { unl++; const uk = ((ox + i) >> 4) + "," + ((oz + k) >> 4); unlc[uk] = (unlc[uk] || 0) + 1; continue; }
    tested++;
    let diff = ab.typeId !== ep.type.id;
    if (!diff && /stairs|slab|door|trapdoor|ladder|rail|fence_gate|button|lantern/.test(ep.type.id)) {
      const a = ab.permutation.getAllStates(), b = ep.getAllStates();
      for (const key in b) if (!/corner/.test(key) && a[key] !== b[key]) { diff = true; break; }
    }
    if (diff) {
      bad++;
      const kk = ep.type.id.replace("minecraft:", "") + "->" + ab.typeId.replace("minecraft:", ""); kinds[kk] = (kinds[kk] || 0) + 1;
      if (ex.length < 12) ex.push((ox + i) + "," + (oy + j) + "," + (oz + k));
      const bk = (ox + i - ((ox + i) % 16 + 16) % 16) + "," + (oz + k - ((oz + k) % 16 + 16) % 16);
      if (!bins[bk]) bins[bk] = { n: 0, e: (ox + i) + "," + (oy + j) + "," + (oz + k) + " " + kk }; bins[bk].n++;
      if (fix) { try { ab.setPermutation(ep); fixed++; } catch (e) { } }
    }
    if (++n % 1500 === 0) yield;
  }
  const top = Object.entries(kinds).sort((a, b) => b[1] - a[1]).slice(0, 8);
  console.warn("[CLAUDE-CMP] done " + id + " " + ox + " " + oy + " " + oz + " size=" + sz.x + "x" + sz.y + "x" + sz.z + " tested=" + tested + " bad=" + bad + " unloaded=" + unl + (unl ? " unl_at=" + JSON.stringify(Object.entries(unlc).sort((p, q) => q[1] - p[1]).slice(0, 6)) : "") + " void=" + voids + (fix ? " fixed=" + fixed : "") + " kinds=" + JSON.stringify(top) + " ex=" + JSON.stringify(ex) + " bins=" + JSON.stringify(Object.entries(bins).sort((a, b) => b[1].n - a[1].n).slice(0, 6).map(([k, v]) => k + ":" + v.n + ":" + v.e)));
}
function startCmp(msg) {
  const a = String(msg).trim().split(/\s+/);
  if (a.length < 4) { console.warn("[CLAUDE-CMP] usage: claude:cmp <id> x y z [fix]"); return; }
  system.runJob(cmpJob(world.getDimension("overworld"), a[0], Number(a[1]), Number(a[2]), Number(a[3]), a[4] === "fix"));
}


// ================= WIPE: removes the footprint of a placed pack structure. `scriptevent claude:wipe <structure id> x y z`
// Every column in which the structure has any block (not "void") is cleared above the ground and its natural terrain is put back (designed area: from terrain_data;
// the skirt zone outside it: height interpolated from the nearest columns that are not part of the footprint). Footprint columns inside the Metro Central tile square are wiped too: place the Metro tiles again afterwards.
function* wipeJob(dim, id, ox, oy, oz) {
  let s = null;
  try { s = world.structureManager.get(id); } catch (e) { console.warn("[CLAUDE-WIPE] error get " + id + ": " + e); return; }
  if (!s) { console.warn("[CLAUDE-WIPE] error structure not found " + id); return; }
  terrLoad();
  const sx = s.size.x, sy = s.size.y, sz = s.size.z, dirty = new Uint8Array(sx * sz); let n = 0, nd = 0;
  for (let i = 0; i < sx; i++) for (let k = 0; k < sz; k++) {
    for (let j = 0; j < sy; j++) {
      let p = null; try { p = s.getBlockPermutation({ x: i, y: j, z: k }); } catch (e) { p = null; }
      if (p) { dirty[i * sz + k] = 1; nd++; break; }
    }
    if (++n % 300 === 0) yield;
  }
  const inD = (x, z) => x >= T_X0 && x < T_X0 + T_NX && z >= T_Z0 && z < T_Z0 + T_NZ;
  const inMetro = (x, z) => x >= -86 && x <= 70 && z >= -78 && z <= 78;
  let cleared = 0, skirt = 0, metro = 0, unread = 0;
  for (let i = 0; i < sx; i++) for (let k = 0; k < sz; k++) {
    if (!dirty[i * sz + k]) continue;
    const x = ox + i, z = oz + k;
    if (inMetro(x, z)) metro++;                                     // (counted only: the Metro Central tiles are placed again after a wipe)
    try {
      if (inD(x, z)) {
        const e = terrE(x, z), nt = 63 + e;
        const sl = Math.max(Math.abs(e - terrE(x + 1, z)), Math.abs(e - terrE(x - 1, z)), Math.abs(e - terrE(x, z + 1)), Math.abs(e - terrE(x, z - 1)));
        colFill(dim, x, nt + 1, nt + 60, z, "minecraft:air");
        terrainColE(dim, x, z, e, sl, false, true); cleared++;
      } else {
        let sw = 0, sh = 0;
        for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          for (let d = 1; d <= 18; d++) {
            const xi = i + dx * d, ki = k + dz * d, isD = (xi >= 0 && xi < sx && ki >= 0 && ki < sz) ? dirty[xi * sz + ki] : 0;
            if (isD) continue;
            const h = natTop(dim, x + dx * d, z + dz * d);
            if (h !== null) { sw += 1 / (d * d); sh += h / (d * d); }
            break;
          }
        }
        if (sw === 0) { unread++; continue; }
        const h = Math.round(sh / sw);
        colFill(dim, x, h + 1, h + 60, z, "minecraft:air");
        terrainColE(dim, x, z, h - 63, 0, false, true); skirt++;
      }
    } catch (e) { unread++; }
    if (++n % 30 === 0) yield;
  }
  console.warn("[CLAUDE-WIPE] done " + id + " " + ox + " " + oy + " " + oz + " dirty=" + nd + " cleared=" + cleared + " skirt=" + skirt + " metro=" + metro + " unread=" + unread);
}
function startWipe(msg) {
  const a = String(msg).trim().split(/\s+/);
  if (a.length < 4) { console.warn("[CLAUDE-WIPE] usage: claude:wipe <id> x y z"); return; }
  system.runJob(wipeJob(world.getDimension("overworld"), a[0], Number(a[1]), Number(a[2]), Number(a[3])));
}

// ================= SKY LIFT: a real elevator (moving cabin) between the ground and the Sky City =================
// Shaft x114..118, z-163..-159 (glass walls + corner pillars). Cabin interior x115..117, z-162..-160: a 3x3 floor row, a roof row
// 4 above it (sea lantern), a control pillar with an in-cabin button. The cabin moves one block per STEP ticks; riders are carried.
// Doors are tinted glass panels in the shaft wall that are open only where the cabin is parked.
// Buttons:  warped_button = call (outside),  crimson_button = go (inside).     Console: scriptevent claude:lift status|call ground|call sky|toggle|park ground|park sky
const LIFT = { x0: 115, x1: 117, z0: -162, z1: -160, ground: 64, sky: 180, step: 2 };
const LIFT_DOOR = "minecraft:light_blue_stained_glass";
const lift = { y: 64, busy: false, riders: [] };

function liftDim() { return world.getDimension("overworld"); }
function blk(x, y, z) { return liftDim().getBlock({ x, y, z }); }

// door panels: ground stop = south wall (z-159); sky stop = south wall (z-159, to the airfield) and north wall (z-163, to the island)
function doorCells(stopY) {
  const walls = stopY === LIFT.ground ? [-159] : [-159, -163];
  const cells = [];
  for (const z of walls) for (let x = LIFT.x0; x <= LIFT.x1; x++) for (let dy = 1; dy <= 3; dy++) cells.push([x, stopY + dy, z]);
  return cells;
}
function setDoors(stopY, open) {
  for (const [x, y, z] of doorCells(stopY)) {
    const b = blk(x, y, z);
    if (b) b.setType(open ? "minecraft:air" : LIFT_DOOR);
  }
}

function cabinKeys(yf) {                      // the blocks that make up the cabin when its floor row is yf
  const cells = [];
  for (let x = LIFT.x0; x <= LIFT.x1; x++) for (let z = LIFT.z0; z <= LIFT.z1; z++) { cells.push([x, yf, z]); cells.push([x, yf + 4, z]); }
  for (let dy = 1; dy <= 3; dy++) cells.push([LIFT.x1, yf + dy, LIFT.z0]);   // control pillar
  cells.push([LIFT.x1 - 1, yf + 2, LIFT.z0]);                                   // in-cabin button (west face of the pillar)
  return cells;
}

function buildCabin(yf) {                      // (re)build the cabin from scratch at floor row yf  (used by `park`)
  const quartz = BlockPermutation.resolve("minecraft:smooth_quartz");
  for (const [x, y, z] of cabinKeys(yf)) {
    const b = blk(x, y, z);
    if (!b) continue;
    if (y === yf || y === yf + 4) b.setPermutation(quartz);
  }
  blk(116, yf + 4, -161)?.setType("minecraft:sea_lantern");
  for (let dy = 1; dy <= 3; dy++) blk(LIFT.x1, yf + dy, LIFT.z0)?.setType("minecraft:quartz_pillar");
  blk(LIFT.x1 - 1, yf + 2, LIFT.z0)?.setPermutation(BlockPermutation.resolve("minecraft:crimson_button", { facing_direction: 4, button_pressed_bit: false }));
}

function clearCabin(yf) {
  for (const [x, y, z] of cabinKeys(yf)) blk(x, y, z)?.setType("minecraft:air");
}

function shiftCabin(yf, dy) {                  // move the whole cabin by dy (+1 or -1) without ever overwriting an unmoved block
  const old = cabinKeys(yf);
  const order = old.slice().sort((a, b) => (dy > 0 ? b[1] - a[1] : a[1] - b[1]));
  const perms = new Map();
  for (const [x, y, z] of order) { const b = blk(x, y, z); if (!b) throw new Error("chunk not loaded at " + x + "," + y + "," + z); perms.set(x + "," + y + "," + z, b.permutation); }
  const newKeys = new Set(old.map(([x, y, z]) => x + "," + (y + dy) + "," + z));
  for (const [x, y, z] of order) {             // destinations first (in safe order), then clear what the cabin left behind
    const nb = blk(x, y + dy, z); if (!nb) throw new Error("chunk not loaded at " + x + "," + (y + dy) + "," + z);
    const pm = perms.get(x + "," + y + "," + z);
    // a button copied while pressed would stay pressed forever (nothing schedules its release) -> always copy it as released
    if (pm.type.id === "minecraft:crimson_button") nb.setPermutation(BlockPermutation.resolve("minecraft:crimson_button", { facing_direction: 4, button_pressed_bit: false }));
    else nb.setPermutation(pm);
  }
  for (const [x, y, z] of old) if (!newKeys.has(x + "," + y + "," + z)) blk(x, y, z)?.setType("minecraft:air");
}

function inCabin(p, yf) {
  const l = p.location;
  return p.dimension.id === "minecraft:overworld" && l.x >= LIFT.x0 && l.x < LIFT.x1 + 1 && l.z >= LIFT.z0 && l.z < LIFT.z1 + 1 && l.y >= yf && l.y < yf + 4.6;
}

function liftSay(msg) { console.warn("[CLAUDE-LIFT] " + msg); }
function liftAction(text) { for (const p of lift.riders) { try { p.onScreenDisplay.setActionBar(text); } catch (e) {} } }

function moveLift(targetY) {
  if (lift.busy || lift.y === targetY) return false;
  lift.busy = true; lift.stall = 0;
  const dir = targetY > lift.y ? 1 : -1;
  try {
    setDoors(lift.y === LIFT.ground ? LIFT.ground : LIFT.sky, false);                 // close the doors where we are parked
    lift.riders = world.getAllPlayers().filter((p) => inCabin(p, lift.y));
    liftAction(dir > 0 ? "§bSky Lift going up..." : "§bSky Lift going down...");
  } catch (e) { lift.busy = false; liftSay("ERROR starting: " + e); return false; }
  try { world.setDynamicProperty("claude:lift_to", targetY); } catch (e) {}           // saved with the position every step: a restart in mid-shaft is finished by the add-on (see worldLoad below)
  liftSay("start " + lift.y + " -> " + targetY + " riders=" + lift.riders.map((p) => p.name).join(","));
  const id = system.runInterval(() => {
    try {
      shiftCabin(lift.y, dir);                                                         // reads everything first: a missing chunk throws before anything is written
      for (const p of lift.riders) {
        if (!p.isValid) continue;
        const l = p.location;
        p.teleport({ x: l.x, y: l.y + dir, z: l.z }, { keepVelocity: false });
      }
      lift.y += dir; lift.stall = 0;
      try { world.setDynamicProperty("claude:lift_y", lift.y); } catch (e) {}
      if (lift.y === targetY) {
        system.clearRun(id);
        setDoors(targetY, true);
        lift.busy = false;
        try { world.setDynamicProperty("claude:lift_to", undefined); } catch (e) {}
        try { liftDim().playSound("random.orb", { x: 116, y: lift.y + 2, z: -161 }); } catch (e) {}
        liftAction("§aArrived");
        liftSay("arrived y=" + lift.y);
      }
    } catch (e) {
      if (/chunk not loaded/.test(String(e)) && ++lift.stall < 1200) { if (lift.stall === 1) liftSay("waiting for chunks at y=" + lift.y); return; }   // everybody left the area: the cabin waits where it is (up to 2 min), the shaft chunks load again when someone comes near
      system.clearRun(id); lift.busy = false;
      liftSay("ERROR at y=" + lift.y + ": " + e);
    }
  }, LIFT.step);
  return true;
}

function callLift(stop) {                      // stop: "ground" | "sky"
  const target = stop === "sky" ? LIFT.sky : LIFT.ground;
  if (lift.busy) return "busy";
  if (lift.y === target) { setDoors(target, true); return "already here"; }
  return moveLift(target) ? "coming" : "failed";
}

function toggleLift() {
  if (lift.busy) return "busy";
  return moveLift(lift.y === LIFT.ground ? LIFT.sky : LIFT.ground) ? "going" : "failed";
}

function parkLift(stop) {                      // repair tool: remove the cabin wherever it is and rebuild it at one end
  const target = stop === "sky" ? LIFT.sky : LIFT.ground;
  clearCabin(lift.y); lift.y = target; buildCabin(target);
  setDoors(LIFT.ground, target === LIFT.ground); setDoors(LIFT.sky, target === LIFT.sky);
  try { world.setDynamicProperty("claude:lift_y", target); } catch (e) {}
  lift.busy = false;
}

function liftCommand(msg) {
  const a = String(msg).trim().split(/\s+/);
  if (a[0] === "status") liftSay("status y=" + lift.y + " busy=" + lift.busy);
  else if (a[0] === "call") liftSay("call " + a[1] + " -> " + callLift(a[1]));
  else if (a[0] === "toggle") liftSay("toggle -> " + toggleLift());
  else if (a[0] === "park") { parkLift(a[1]); liftSay("parked at " + lift.y); }
  else liftSay("usage: claude:lift status | call ground|sky | toggle | park ground|sky");
}

try {
  world.afterEvents.worldLoad.subscribe(() => {
    try {
      const saved = world.getDynamicProperty("claude:lift_y");
      if (typeof saved === "number") lift.y = saved;
      liftSay("loaded, cabin at y=" + lift.y);
      if (lift.y !== LIFT.ground && lift.y !== LIFT.sky) {                           // the server stopped with the cabin in mid-shaft: finish the trip (target saved, else the nearer end)
        const to = world.getDynamicProperty("claude:lift_to");
        const tgt = (to === LIFT.ground || to === LIFT.sky) ? to : (lift.y - LIFT.ground < LIFT.sky - lift.y ? LIFT.ground : LIFT.sky);
        liftSay("cabin was left at y=" + lift.y + ": continuing to y=" + tgt);
        system.runTimeout(() => { try { moveLift(tgt); } catch (e) { liftSay("resume error " + e); } }, 100);
      }
    } catch (e) { liftSay("load error: " + e); }
  });
  world.afterEvents.buttonPush.subscribe((ev) => {
    const b = ev.block;
    if (b.dimension.id !== "minecraft:overworld" || b.location.x < 113 || b.location.x > 119 || b.location.z < -165 || b.location.z > -157) return;
    if (b.typeId === "minecraft:warped_button") {
      const r = callLift(b.location.y > 120 ? "sky" : "ground");
      try { ev.source.onScreenDisplay.setActionBar(r === "coming" ? "§aThe Sky Lift is on its way" : r === "already here" ? "§aThe Sky Lift is here - doors open" : "§eThe Sky Lift is moving - it will be with you in a moment"); } catch (e) {}
    }
    else if (b.typeId === "minecraft:crimson_button") { if (toggleLift() === "busy") { try { ev.source.onScreenDisplay.setActionBar("§eThe lift is already moving"); } catch (e) {} } }
  });
} catch (e) {
  console.warn("[CLAUDE-LIFT] FAILED to register: " + e);
}

try {
  system.afterEvents.scriptEventReceive.subscribe((ev) => {
    if (ev.id === "claude:check") {
      startCheck(ev.message, false);
    } else if (ev.id === "claude:wipe") {
      startWipe(ev.message);
    } else if (ev.id === "claude:cmp") {
      startCmp(ev.message);
    } else if (ev.id === "claude:checkold") {
      startCheck(ev.message, true);
    } else if (ev.id === "claude:skirt") {
      startSkirt(ev.message);
    } else if (ev.id === "claude:skirttrees") {
      startSkirtTrees(ev.message);
    } else if (ev.id === "claude:restore") {
      startRestore(ev.message);
    } else if (ev.id === "claude:roads") {
      startRoads(ev.message);
    } else if (ev.id === "claude:trees") {
      startTrees(ev.message);
    } else if (ev.id === "claude:terrain") {
      startTerrain(ev.message);
    } else if (ev.id === "claude:lift") {
      liftCommand(ev.message);
    } else if (ev.id === "claude:hmap") {
      startHmap(ev.message);
    } else if (ev.id === "claude:scan") {
      startScan(ev.message);
    } else if (ev.id === "claude:where") {
      console.warn("[CLAUDE-WHERE] " + JSON.stringify(world.getAllPlayers().map(describe)));
    } else if (ev.id === "claude:c") {
      const p = ev.sourceEntity;
      if (p && p.typeId === "minecraft:player") handleRequest(p, ev.message);
      else console.warn("[CLAUDE] " + JSON.stringify({ player: null, text: String(ev.message) }));
    }
  });

  system.beforeEvents.startup.subscribe((ev) => {
    try {
      ev.customCommandRegistry.registerCommand(
        {
          name: "claude:c",
          description: "Ask Claude to build or change something. Put the request in quotes.",
          permissionLevel: CommandPermissionLevel.GameDirectors,
          cheatsRequired: true,
          mandatoryParameters: [{ name: "request", type: CustomCommandParamType.String }],
        },
        (origin, request) => {
          const p = origin.sourceEntity;
          if (p && p.typeId === "minecraft:player") system.run(() => handleRequest(p, request));
          return { status: CustomCommandStatus.Success };
        },
      );
    } catch (e) {
      console.warn("[CLAUDE-BRIDGE] command registration FAILED: " + e);
    }
  });

  console.warn("[CLAUDE-BRIDGE] ready scriptEvent=" + typeof system.afterEvents.scriptEventReceive.subscribe);
} catch (e) {
  console.warn("[CLAUDE-BRIDGE] FAILED to start: " + e);
}
