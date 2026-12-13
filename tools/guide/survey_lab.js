// Lab only: top-down survey of the world (surface block + height of every 2nd column, 4th outside the inner box).   scriptevent sv:run x1 z1 x2 z2 ix1 iz1 ix2 iz2  (multiples of 128).  Read by world_map.py parse
import { world, system } from "@minecraft/server";
let errs = 0, serial = 0; const ids = new Map(), T = 128; let q = [], busy = 0, done = 0, total = 0;
const name = (t) => { if (!ids.has(t)) { ids.set(t, ids.size); console.warn(`[SVD] ${ids.get(t)} ${t}`); } return ids.get(t); };
const RAY = { includeLiquidBlocks: true, includePassableBlocks: true, maxDistance: 380, excludeTypes: ["minecraft:light_block", "minecraft:barrier", "minecraft:structure_void"] };
function top(d, x, z) { return d.getBlockFromRay({ x: x + 0.5, y: 319, z: z + 0.5 }, { x: 0, y: -1, z: 0 }, RAY)?.block; }           // (getTopmostBlock would skip leaves, water, ice and glass)
const cell = (d, x, z) => { const b = top(d, x, z); if (!b) return "!"; const s = name(b.typeId).toString(36) + ":" + b.location.y; if (!b.isLiquid) return s; const f = d.getTopmostBlock({ x, z }); return f ? s + ":" + f.location.y : s; };   // liquid: height of the floor too
function* tile(d, t, n, slot) {
  for (let z = t.z; z < t.z + T; z += t.s) {
    const o = []; for (let x = t.x; x < t.x + T; x += t.s) { let s = "!"; try { s = cell(d, x, z); } catch (e) { if (errs++ < 5) console.warn(`[SVE] ${e}`); } o.push(s); }
    console.warn(`[SV] ${t.x} ${z} ${t.s} ${o.join(",")}`); yield;
  }
  d.runCommand(`tickingarea remove ${n}`); busy--; done++; console.warn(`[SVP] ${done}/${total}`); system.runTimeout(() => start(slot), 10);
}
function start(slot) {
  const t = q.shift(); if (!t) return; busy++; const d = world.getDimension("overworld"), n = `sv${++serial}`;
  d.runCommand(`tickingarea add ${t.x} 0 ${t.z} ${t.x + T - 1} 0 ${t.z + T - 1} ${n} true`); let w = 0;
  const id = system.runInterval(() => {
    let ok = true; for (let x = t.x + 8; x < t.x + T && ok; x += 16) for (let z = t.z + 8; z < t.z + T && ok; z += 16) if (!d.isChunkLoaded({ x, y: 0, z })) ok = false;
    if (!ok && ++w < 120) return; system.clearRun(id); if (!ok) console.warn(`[SV!] timeout ${t.x} ${t.z}`);
    system.runTimeout(() => system.runJob(tile(d, t, n, slot)), 20);
  }, 10);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id === "sv:run") { const [x1, z1, x2, z2, ix1, iz1, ix2, iz2] = ev.message.split(" ").map(Number);
    for (let x = x1; x < x2; x += T) for (let z = z1; z < z2; z += T) q.push({ x, z, s: x >= ix1 && x < ix2 && z >= iz1 && z < iz2 ? 2 : 4 });
    if (ev.message.includes("only")) { const want = new Set(ev.message.split("only ")[1].split(" ")); q = q.filter((t) => want.has(`${t.x},${t.z}`)); } total = q.length; for (let i = 0; i < 7; i++) system.runTimeout(() => start(i), i * 5); console.warn(`[SVP] start ${total}`); }
});
console.warn("[SVP] ready");
