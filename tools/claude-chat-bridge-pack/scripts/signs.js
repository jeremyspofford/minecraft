// Entrance signs.   scriptevent claude:sign <x> <y|auto> <z> <N|E|S|W> <mat> <line1>|<line2>|<line3>|<line4>
// Looks for a free spot (solid ground, 3 free blocks above) around x,z (expanding rings, radius <= 8), places a standing sign facing the given way (the way the front looks), sets and waxes the text,
// and puts a fence post with a lantern beside it.  A sign with the same first line within 8 blocks is reused (text refreshed), so the job is idempotent.   The chunks must be loaded.
import { system, world, BlockPermutation } from "@minecraft/server";
const TAG = "[CLAUDE-SIGN]";
const DIRV = { S: 0, W: 4, N: 8, E: 12 };                                   // ground_sign_direction: the way the front faces (0 = south ... 4 west, 8 north, 12 east)
const MAT = { oak: "minecraft:standing_sign", spruce: "minecraft:spruce_standing_sign", birch: "minecraft:birch_standing_sign", darkoak: "minecraft:darkoak_standing_sign", acacia: "minecraft:acacia_standing_sign", crimson: "minecraft:crimson_standing_sign", warped: "minecraft:warped_standing_sign" };
const BAD = /leaves|glass|slab|stairs|fence|wall|carpet|rail|snow|water|lava|sign|lantern|door|trapdoor|bars|pane|log|plant|grass$|flower|vine|torch|button|bed|chest|barrel|crop/;
function okBase(b) { return b && !b.isAir && !b.isLiquid && b.isSolid && !BAD.test(b.typeId.replace("minecraft:", "")) || (b && /^minecraft:(grass_block|dirt|sand|gravel|stone|cobblestone|polished_andesite|stone_bricks|smooth_stone|smooth_quartz|yellow_concrete|black_concrete|gray_concrete|dirt_path|prismarine_bricks|deepslate_bricks|cobbled_deepslate|moss_block|spruce_planks|oak_planks|polished_deepslate|bricks|red_sand|podzol|mud|clay|snow_block|tuff|andesite|diorite)$/.test(b.typeId)); }
function spotAt(dim, x, z, y) {
  const ys = y === null ? (() => { try { const t = dim.getTopmostBlock({ x, z }); return t ? [t.location.y + 1] : []; } catch (e) { return []; } })() : [y + 1, y, y + 2, y - 1];
  for (const yy of ys) {
    const base = dim.getBlock({ x, y: yy - 1, z });
    if (!okBase(base)) continue;
    let free = true;
    for (let k = 0; k < 3; k++) { const a = dim.getBlock({ x, y: yy + k, z }); if (!a || !(a.isAir)) { free = false; break; } }
    if (free) return yy;
  }
  return null;
}
function findSpot(dim, x, z, y) {
  for (let r = 0; r <= 8; r++) {
    for (let dx = -r; dx <= r; dx++) for (let dz = -r; dz <= r; dz++) {
      if (Math.max(Math.abs(dx), Math.abs(dz)) !== r) continue;
      let yy; try { yy = spotAt(dim, x + dx, z + dz, y); } catch (e) { yy = null; }
      if (yy !== null) return { x: x + dx, y: yy, z: z + dz };
    }
  }
  return null;
}
function findExisting(dim, x, y, z, first) {                                   // y === null ('auto'): look at the sign height of every column (top block, +1, -1) so a re-run also finds signs on hills / above y66
  for (let dx = -8; dx <= 8; dx++) for (let dz = -8; dz <= 8; dz++) {
    let ys;
    if (y === null) { try { const t = dim.getTopmostBlock({ x: x + dx, z: z + dz }); ys = t ? [t.location.y, t.location.y + 1, t.location.y - 1] : []; } catch (e) { continue; } }
    else ys = [y, y + 1, y - 1, y + 2];
    for (const yy of ys) {
      let b; try { b = dim.getBlock({ x: x + dx, y: yy, z: z + dz }); } catch (e) { continue; }
      if (!b || !b.typeId.includes("standing_sign")) continue;
      try { const t = b.getComponent("minecraft:sign")?.getText() ?? ""; if (String(t).split("\n")[0] === first) return b; } catch (e) {}
    }
  }
  return null;
}
function placeSign(dim, a) {
  const [x, ys, z, d, mat, text] = a; const y = ys === "auto" ? null : Number(ys), lines = text.split("|"), first = lines[0];
  const ex = findExisting(dim, Number(x), y, Number(z), first);
  let b = ex, pos;
  if (!b) {
    pos = findSpot(dim, Number(x), Number(z), y);
    if (!pos) { console.warn(TAG + " FAILED no spot near " + x + "," + ys + "," + z + " (" + first + ")"); return; }
    b = dim.getBlock(pos);
    b.setPermutation(BlockPermutation.resolve(MAT[mat] ?? MAT.oak, { ground_sign_direction: DIRV[d] ?? 0 }));
    const side = { E: [0, 1], W: [0, -1], N: [1, 0], S: [-1, 0] }[d] ?? [0, 1];          // a fence post + lantern at the sign's right-hand side
    const px = pos.x + side[0] * 2, pz = pos.z + side[1] * 2, py = pos.y;
    try { const pb = dim.getBlock({ x: px, y: py, z: pz }), pb2 = dim.getBlock({ x: px, y: py + 1, z: pz }), under = dim.getBlock({ x: px, y: py - 1, z: pz });
      if (pb.isAir && pb2.isAir && under && okBase(under)) { pb.setType("minecraft:oak_fence"); pb2.setType("minecraft:lantern"); } } catch (e) {}
  } else pos = b.location;
  const s = b.getComponent("minecraft:sign");
  if (!s) { console.warn(TAG + " FAILED no sign component at " + pos.x + "," + pos.y + "," + pos.z + " (" + first + ")"); return; }
  s.setText(lines.join("\n")); try { s.setWaxed(true); } catch (e) {}
  console.warn(TAG + " done " + first + " @ " + pos.x + "," + pos.y + "," + pos.z + (ex ? " (existing)" : ""));
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:sign") return;
  const m = String(ev.message || "").trim(), p = m.split(/\s+/);
  if (p.length < 6) { console.warn(TAG + " usage: claude:sign x y|auto z N|E|S|W mat l1|l2|l3|l4"); return; }
  const text = m.split(/\s+/).slice(5).join(" ");
  try { placeSign(world.getDimension("overworld"), [p[0], p[1], p[2], p[3], p[4], text]); } catch (e) { console.warn(TAG + " ERROR " + e); }
});
